"""A scratch Factory world for the end-to-end lifecycle test.

Real in this world: the runner built by `build_runner` (its socket, stores, timers and command bus), the
`celestia` CLI in its own process, git and the local bare repo it clones and pushes to, tmux and the Agent
windows it opens, `factory-exec`, the deployed `.factory-runtime` and the JSONL records under `.factory/`.
Fake, because they need a secret or another host: the GitHub App token and the GitHub API, and the pinned
`claude` binary — a stand-in that answers `--version`, `agents --json` and acts as an Agent that reads its
inbox and reports its final save. `bin/git` only points the product repo's URL at the local bare repo, and
`bin/launchctl` only records the line it was called with. `caffeinate` is the real one: it holds the
runner's own pid and leaves with it.

Every path stays under one short scratch root: an Agent's session connects to the home's socket through
its absolute `FACTORY_HOME`, and a macOS socket path holds 103 bytes.
"""

import asyncio
import contextlib
import json
import os
import shutil
import signal
import subprocess
import sys
import threading
import time
from dataclasses import replace
from pathlib import Path

from celestia.apps.runner_app import build_runner, real_outside_calls
from celestia.modules.github_writes.usecases.fakes import FakeGitHub
from celestia.modules.publishing.usecases.fakes import FakeAppToken
from celestia.shared.config.fakes import install_config, set_key
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.github_repo import GitHubRepo

REPO = GitHubRepo("acme", "shop")
PIN = "2.1.308"
PROJECT = Path(__file__).resolve().parents[2]
SOURCE_RUNTIME = PROJECT / "runtime"
ROLES = ("po", "architect", "delivery-manager", "review-lead", "operations-director")
DISPLAY_NAMES = ("Nahida", "Zhongli", "Domain Keeper", "Neuvillette", "Asmoday")
# What the installer puts in the product with BMAD 6.12.4: every Role skill and each BMAD skill it names.
BMAD_SKILLS = (
    "bmad-architecture",
    "bmad-correct-course",
    "bmad-retrospective",
    "bmad-build",
    "bmad-deep-recon",
    "bmad-spec",
    "bmad-create-epics-and-stories",
    "bmad-sprint-planning",
)
TMUX = ("tmux", "-L", "celestia")
SOCKET_WAIT_SECONDS = 10
CLI_TIMEOUT_SECONDS = 45
SHUTDOWN_WAIT_SECONDS = 15
GIT_IDENTITY = ("-c", "user.name=Celestia E2E", "-c", "user.email=e2e@example.com")
# What the stand-in Agent looks for in its inbox before it reports its final save.
STOP_NOTICE = "The Factory is stopping."

CLAUDE_STAND_IN = '''#!/usr/bin/env python3
"""Stand-in `claude`: the three calls the Factory makes, and one Agent that obeys a stop notice."""

import json
import os
import socket
import sys
import time

STATE = {state!r}
POLL_SECONDS = 0.5
STOP_NOTICE = {notice!r}


def call(home, method, params):
    connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
    connection.settimeout(5)
    connection.connect(os.path.join(home, "registry", "runner.sock"))
    request = {{"jsonrpc": "2.0", "id": 1, "method": method, "params": params}}
    connection.sendall((json.dumps(request) + "\\n").encode("utf-8"))
    line = b""
    while b"\\n" not in line:
        chunk = connection.recv(65536)
        if not chunk:
            break
        line += chunk
    connection.close()
    return json.loads(line.split(b"\\n", 1)[0])


def live_agents():
    agents = []
    for name in sorted(os.listdir(STATE)):
        try:
            with open(os.path.join(STATE, name), encoding="utf-8") as file:
                document = json.load(file)
        except (OSError, ValueError):
            continue
        try:
            os.kill(document["pid"], 0)
        except OSError:
            continue
        agents.append(
            {{
                "sessionId": document["sessionId"],
                "name": document["name"],
                "pid": document["pid"],
                "status": "busy",
            }}
        )
    return agents


def act_as_agent(argv):
    flag = "--session-id" if "--session-id" in argv else "--resume"
    session_id = argv[argv.index(flag) + 1]
    name = argv[argv.index("--name") + 1]
    home = os.environ["FACTORY_HOME"]
    path = os.path.join(STATE, session_id + ".json")
    with open(path, "w", encoding="utf-8") as file:
        json.dump({{"sessionId": session_id, "name": name, "pid": os.getpid()}}, file)
    try:
        while True:
            reply = call(home, "agent.inbox", {{}})
            data = (reply.get("result") or {{}}).get("data") or {{}}
            stopping = any(
                item.get("item") == "notice" and item.get("summary", "").startswith(STOP_NOTICE)
                for item in data.get("items", [])
            )
            if stopping:
                request_id = os.environ["FACTORY_AGENT_ID"] + ":final-save:e2e"
                call(home, "agent.final-save", {{"request_id": request_id}})
            time.sleep(POLL_SECONDS)
    finally:
        os.unlink(path)


def main(argv):
    if argv == ["--version"]:
        print({pin!r} + " (Claude Code)")
        return 0
    if argv == ["agents", "--json"]:
        print(json.dumps(live_agents()))
        return 0
    if argv == ["auth", "status", "--json"]:
        print(json.dumps({{"loggedIn": True, "authMethod": "oauth"}}))
        return 0
    return act_as_agent(argv)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
'''

GIT_STAND_IN = """#!/bin/sh
# End-to-end stand-in for git: the product repo's URL resolves to this run's bare repo, so a clone,
# fetch or push never leaves the machine. `remote get-url` still answers the configured github.com URL,
# which is what the CLI reads to name the repo.
case "$*" in
  *" remote get-url "*) exec {git} "$@" ;;
esac
exec {git} -c "url.{origin}.insteadOf={url}" "$@"
"""

LAUNCHCTL_STAND_IN = """#!/bin/sh
# End-to-end stand-in for launchctl: no job is loaded, only the call is kept.
echo "launchctl $*" >> {log}
if [ "$1" = "print" ]; then
  exit 1
fi
exit 0
"""


class ScratchFactory:
    """One scratch home, its product repo, its bare origin and the runner that serves them."""

    def __init__(self, root: Path) -> None:
        self.root = root
        # Every path here stays short: a macOS socket path holds 103 bytes, and an Agent's session
        # connects to the home's socket through its absolute `FACTORY_HOME`.
        self.home = FactoryHome(root / "home/.celestia/acme-shop")
        self.user_home = root / "home"
        self.tools = root / "home/.celestia/tools/claude"
        self.origin = root / "origin.git"
        self.product = root / "product"
        # Inside the checkout: the Agents read the Blueprint from `staging`, never from the User's folder.
        self.blueprint = root / "product/blueprint"
        self.bin = root / "bin"
        self.agent_state = root / "agents"
        self.launchd_log = root / "launchd.log"
        self.token = FakeAppToken()
        self.github = FakeGitHub()
        self.runner = None
        self.last_cli = None
        self._loop = None
        self._thread = None
        self._stop = None
        self._serving = None

    @property
    def installed(self) -> Path:
        """The Factory installed in the product repo: a real tree the deploy can copy (AD-9, AD-22)."""
        return self.product / ".factory-runtime"

    @property
    def cli_app(self) -> Path:
        """The `celestia` entry the Agents run: the one installed in the product repo, as `bin/celestia`."""
        return self.installed / "celestia/apps/cli_app.py"

    def prepare(self) -> None:
        for folder in (self.user_home, self.product, self.bin, self.agent_state):
            folder.mkdir(parents=True, exist_ok=True)
        self._install_factory()
        self._write_blueprint()
        self._write_skills()
        self._build_origin()
        self._write_launchctl()
        self._write_claude()
        # Last: once `bin` is on PATH, every later git call of this process would take the stand-in too.
        self._write_git()

    @property
    def search_path(self) -> str:
        """`bin` first, so the runner's `git` and `launchctl` are the stand-ins, and the real tools after."""
        return f"{self.bin}:{os.environ.get('PATH', '')}"

    def _install_factory(self) -> None:
        shutil.copytree(SOURCE_RUNTIME, self.installed, ignore=shutil.ignore_patterns("__pycache__", "*.pyc"))
        shutil.rmtree(self.installed / "config")
        install_config(self.installed / "config", "python")
        # The CLI opens iTerm2 on a start unless the config says no; this run has no view to open.
        set_key(self.installed / "config", "open_iterm_on_start", "false")

    def _build_origin(self) -> None:
        """Commit the installed Factory as the product repo, and push it to the bare repo that stands in
        for GitHub. The checkout keeps a github.com `origin`, which is what the CLI reads."""
        self._git("init", "--quiet", "--initial-branch=main", str(self.product))
        self._git("-C", str(self.product), "add", "--all")
        self._git("-C", str(self.product), *GIT_IDENTITY, "commit", "--quiet", "-m", "the product repo")
        self._git("init", "--quiet", "--bare", str(self.origin))
        self._git("-C", str(self.product), "remote", "add", "origin", REPO.url)
        self._git("-C", str(self.product), "remote", "add", "local", str(self.origin))
        self._git("-C", str(self.product), "push", "--quiet", "local", "main")

    def _write_launchctl(self) -> None:
        script = self.bin / "launchctl"
        script.write_text(LAUNCHCTL_STAND_IN.format(log=self.launchd_log), encoding="utf-8")
        script.chmod(0o755)

    def _write_git(self) -> None:
        git = shutil.which("git") or "/usr/bin/git"
        script = self.bin / "git"
        script.write_text(
            GIT_STAND_IN.format(git=git, origin=self.origin.as_uri(), url=REPO.url), encoding="utf-8"
        )
        script.chmod(0o755)

    def _write_claude(self) -> None:
        folder = self.tools / PIN
        folder.mkdir(parents=True, exist_ok=True)
        binary = folder / "claude"
        binary.write_text(
            CLAUDE_STAND_IN.format(state=str(self.agent_state), notice=STOP_NOTICE, pin=PIN),
            encoding="utf-8",
        )
        binary.chmod(0o755)
        # The start refuses `CF606` unless the pin's last smoke run passed; this run proved no binary.
        (folder / "smoke-test.jsonl").write_text(
            json.dumps({"pin": PIN, "passed": True}) + "\n", encoding="utf-8"
        )

    def _write_blueprint(self) -> None:
        for part in (
            "intent/i.md",
            "prds/p.md",
            "architecture/a.md",
            "design/d.md",
            "SPEC.md",
            "holdouts/h.md",
        ):
            path = self.blueprint / part
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("text\n", encoding="utf-8")

    def _write_skills(self) -> None:
        """A product after `npx celestia-factory install` and BMAD 6.12.4: Role skills and their needs."""
        installed = self.product / ".claude" / "skills"
        shutil.copytree(PROJECT / "skills", installed)
        for name in BMAD_SKILLS:
            folder = installed / name
            folder.mkdir(parents=True, exist_ok=True)
            (folder / "SKILL.md").write_text(
                f"---\nname: {name}\ndescription: a BMAD skill\n---\n", encoding="utf-8"
            )

    def start_runner(self) -> None:
        outside = real_outside_calls(self.home, REPO)
        outside = replace(
            outside,
            app_token=lambda config: self.token,
            github=lambda token, renew, board_token: self.github,
        )
        self.runner = build_runner(self.home, REPO, self.installed / "config", outside)
        self._loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._loop.run_forever, name="e2e-runner", daemon=True)
        self._thread.start()
        self._stop = asyncio.Event()
        self._serving = asyncio.run_coroutine_threadsafe(self.runner.serve(self._stop), self._loop)
        self._wait_for_socket()

    def _wait_for_socket(self) -> None:
        deadline = time.monotonic() + SOCKET_WAIT_SECONDS
        while time.monotonic() < deadline:
            if self._serving.done():
                self._serving.result()  # the runner failed to start; raise its error
            if self.home.socket.exists():
                return
            time.sleep(0.02)
        raise AssertionError(f"the runner did not open {self.home.socket} within {SOCKET_WAIT_SECONDS} s")

    def cli(self, *arguments: str) -> dict:
        """One real `celestia` process against the socket; its response object as the JSON it printed."""
        command = f"celestia {' '.join(arguments)}"
        try:
            self.last_cli = subprocess.run(
                [sys.executable, str(self.cli_app), *arguments, "--json"],
                cwd=self.product,
                env=self._cli_environment(),
                capture_output=True,
                text=True,
                timeout=CLI_TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise AssertionError(f"`{command}` did not answer within {CLI_TIMEOUT_SECONDS} s") from None
        try:
            return json.loads(self.last_cli.stdout)
        except ValueError:
            raise AssertionError(
                f"`{command}` printed no response object; stderr: {self.last_cli.stderr}"
            ) from None

    def cli_in_shell(self, pipeline: str) -> subprocess.CompletedProcess:
        """One shell line that runs `celestia`, so a case can close a stream the way the User's pipe does.

        `pipefail` makes the line's status the command's, not the last reader's.
        """
        try:
            return subprocess.run(
                ["/bin/bash", "-o", "pipefail", "-c", pipeline],
                cwd=self.product,
                env=self._cli_environment(),
                capture_output=True,
                text=True,
                timeout=CLI_TIMEOUT_SECONDS,
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise AssertionError(f"`{pipeline}` did not answer within {CLI_TIMEOUT_SECONDS} s") from None

    def _cli_environment(self) -> dict[str, str]:
        return {
            **os.environ,
            "HOME": str(self.user_home),
            "FACTORY_HOME": str(self.home.root),
            "PATH": self.search_path,
        }

    def sessions(self) -> list[dict]:
        try:
            document = json.loads(Path(self.home.sessions_file).read_text(encoding="utf-8"))
        except FileNotFoundError:
            return []
        return document["sessions"]

    def records(self, agent_id: str) -> list[dict]:
        """The Agent's own record log in the scratch `.factory/`; a missing log reads as nothing."""
        path = Path(self.home.factory_root) / "agents" / agent_id / "sessions.jsonl"
        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            return []
        return [json.loads(line) for line in lines if line.strip()]

    def snapshot(self, name: str) -> dict:
        return json.loads((Path(self.home.factory_root) / name).read_text(encoding="utf-8"))

    def windows(self) -> list[str]:
        completed = subprocess.run(
            [*TMUX, "list-windows", "-t", "factory", "-F", "#{window_name}"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        return [line for line in completed.stdout.splitlines() if line.strip()]

    def panes(self) -> list[tuple[str, str]]:
        """Every pane of the private server as `(tab, running command)`; one tab is one tmux window."""
        completed = subprocess.run(
            [*TMUX, "list-panes", "-a", "-F", "#{window_name} #{pane_current_command}"],
            capture_output=True,
            text=True,
            timeout=10,
            check=False,
        )
        return [tuple(line.split(" ", 1)) for line in completed.stdout.splitlines() if line.strip()]

    def launchd_calls(self) -> list[str]:
        try:
            return self.launchd_log.read_text(encoding="utf-8").splitlines()
        except FileNotFoundError:
            return []

    def close(self) -> None:
        """Stop the runner, end every Agent process this run started, and leave no read-only folder."""
        if self._stop is not None and self._serving is not None:
            self._loop.call_soon_threadsafe(self._stop.set)
            # A runner that failed is already reported by the test; cleanup only has to finish.
            with contextlib.suppress(Exception):
                self._serving.result(timeout=SHUTDOWN_WAIT_SECONDS)
        if self._loop is not None:
            self._loop.call_soon_threadsafe(self._loop.stop)
            self._thread.join(timeout=5)
            self._loop.close()
        # The server is closed: a dead window can no longer be taken for a crash and resumed.
        subprocess.run([*TMUX, "kill-server"], capture_output=True, check=False)
        for session in self.sessions():
            pid = session.get("pid")
            if isinstance(pid, int):
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass
        self._make_writable()

    def _make_writable(self) -> None:
        """The deploy clears every write bit; the fixture can only remove a tree it may write to."""
        for folder, _, files in os.walk(self.root):
            os.chmod(folder, 0o755)
            for name in files:
                path = Path(folder) / name
                if not path.is_symlink():
                    path.chmod(0o644)

    def _git(self, *arguments: str) -> None:
        subprocess.run(["git", *arguments], capture_output=True, text=True, timeout=60, check=True)
