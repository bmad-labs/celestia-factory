"""Lay out the Story 3.7 UAT harness: a scratch home, a scratch runtime with a fixed token, a local bare
origin with `staging` and `main`, a `factory/state` gate clone plus the runner's `gate/merge` worktree, a
work clone whose `po` worktree is on `plan/epic-3`, a GitHub stand-in on PATH and a board with project 3.

The `gh-state.json` it writes seeds `main_sha` from the origin's `main`, so the stand-in answers
`api repos/acme/uat37/commits/main` with a real head and the watch stores that head on its first loop.
Nothing here touches the User's GitHub, keychain, product repo or tmux server.
"""

import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path("/tmp/cfuat-37")
HOME = ROOT / "home"
RUNTIME = ROOT / "runtime"
BIN = ROOT / "bin"
ORIGIN = ROOT / "origin.git"
RUN_DIR = Path(__file__).resolve().parent
PROJECT = Path(os.environ.get("PROJECT_ROOT") or Path(__file__).resolve().parents[4])

EPICS = """# Epics

## Epic 1: Accounts
- 1-1: Login form
"""

TOKEN_STAND_IN = '''"""UAT stand-in: the Factory App installation token, with no keychain and no network (Story 3.6)."""

from celestia.shared.domain.types.app_identity import AppIdentity


class AppTokenOnFirstUse:
    """Answers a fake token per mint; `renew` moves it, so a 401 retry is visible in the gh log."""

    def __init__(self, config, build):
        self._minted = 0

    def current(self):
        return f"uat-token-{self._minted + 1}"

    def renew(self):
        self._minted += 1
        return f"uat-token-{self._minted + 1}"

    def identity(self):
        return AppIdentity("celestia-factory", 4242)
'''

# After its first deploy the runner reloads through launchd, which gives the new process none of the harness's
# environment: it would find the real `gh`, and the job would stay in the guest after the case.
LAUNCHD_STAND_IN = """

# UAT stand-in: the runner keeps its first process.
MacosLaunchdApi.write_plist = lambda self, job: Path("/tmp/cfuat-37/launchd.plist")
MacosLaunchdApi.reload_after_exit = lambda self, label, plist: None
"""

# `UAT_REAL_LAUNCHD=1` keeps the real reload: launchd starts the runner through its launcher, and the stand-ins
# reach that process through the folder of `uv`, which leads the job's PATH.
REAL_LAUNCHD = os.environ.get("UAT_REAL_LAUNCHD", "") == "1"
JOB_TOOLS = ("uv", "tmux", "python3.14")

# `UAT_INSTALLED=1` makes the scratch product look like an installed one, for a real Agent: both branches hold
# the runtime without its tests, the Factory skills and the User Priorities.
INSTALLED = os.environ.get("UAT_INSTALLED", "") == "1"
PRIORITIES = "# User Priorities\n\n1. The Factory stays safe for me.\n2. A clear text for each reader.\n"

SETTINGS = {
    "budget_usd_per_day": "25",
    "user_priorities_path": '"docs/priorities.md"',
    "user_github_login": '"octocat"',
    "always_review": '["src/auth/**"]',
    "github_app_id": "123456",
    "github_installation_id": "7890",
    "board_project_number": "3",
}
if os.environ.get("UAT_DIRECTOR_MERGES", "") == "0":
    SETTINGS["director_merges_proposals"] = "false"

BOARD = {
    "project": {"id": "PVT_board3", "number": 3, "title": "the product board"},
    "fields": [
        {
            "id": "PVTF_status",
            "name": "Status",
            "type": "SINGLE_SELECT",
            "options": [
                {"id": "PVTSS_todo", "name": "Todo"},
                {"id": "PVTSS_done", "name": "Done"},
            ],
        }
    ],
    "items": [],
}


def run(*arguments, cwd=None):
    return subprocess.run(arguments, cwd=cwd, check=True, capture_output=True, text=True)


def config(directory: Path) -> None:
    """A config folder the runner loads: the shipped defaults, the User keys, the python checks."""
    shutil.copytree(
        PROJECT / "runtime/config",
        directory,
        ignore=shutil.ignore_patterns("__pycache__", "test_*"),
        dirs_exist_ok=True,
    )
    path = directory / "factory.toml"
    text = path.read_text(encoding="utf-8")
    for key, value in SETTINGS.items():
        text = re.sub(rf"^{re.escape(key)} = .*$", f"{key} = {value}", text, count=1, flags=re.MULTILINE)
    path.write_text(text, encoding="utf-8")
    shutil.copy(PROJECT / "installer/presets/python/quality.toml", directory / "quality.toml")


def runtime() -> None:
    """The runtime the runner and the CLI run from, with `factory.toml` read from `$FACTORY_HOME/config`."""
    shutil.copytree(
        PROJECT / "runtime", RUNTIME, ignore=shutil.ignore_patterns("__pycache__"), dirs_exist_ok=True
    )
    (RUNTIME / "celestia/shared/api/impl/app_token_on_first_use.py").write_text(
        TOKEN_STAND_IN, encoding="utf-8"
    )
    if not REAL_LAUNCHD:
        launchd = RUNTIME / "celestia/shared/api/impl/macos_launchd_api.py"
        launchd.write_text(launchd.read_text(encoding="utf-8") + LAUNCHD_STAND_IN, encoding="utf-8")
    config(HOME / "config")
    shutil.rmtree(RUNTIME / "config")
    (RUNTIME / "config").mkdir()
    for entry in (HOME / "config").iterdir():
        (RUNTIME / "config" / entry.name).symlink_to(entry)


def shims() -> None:
    BIN.mkdir(parents=True, exist_ok=True)
    gh = BIN / "gh"
    # launchd passes none of the case's environment, so the stand-in's files are written into the shim.
    names = ("UAT_GH_STATE", "UAT_GH_LOG", "UAT_BOARD_STATE", "UAT_ORIGIN")
    defaults = "".join(f'export {name}="${{{name}:-{os.environ[name]}}}"\n' for name in names)
    gh.write_text(f'#!/bin/sh\n{defaults}exec python3 "{RUN_DIR}/fake-gh.py" "$@"\n', encoding="utf-8")
    for tool in JOB_TOOLS if REAL_LAUNCHD else ():
        found = shutil.which(tool)
        if found is not None:
            (BIN / tool).symlink_to(found)
    gh.chmod(0o755)
    cli = BIN / "celestia"
    cli.write_text(
        f'#!/bin/sh\nexec uv run --no-project "{RUNTIME}/celestia/apps/cli_app.py" "$@"\n',
        encoding="utf-8",
    )
    cli.chmod(0o755)
    tools = ROOT / "tools/claude/2.1.308"
    tools.mkdir(parents=True, exist_ok=True)
    claude = tools / "claude"
    claude.write_text(f'#!/bin/sh\nexec python3 "{RUN_DIR}/claude-stand-in.py" "$@"\n', encoding="utf-8")
    claude.chmod(0o755)


def commit(path: Path, message: str, allow_empty: bool = False) -> None:
    run(
        "git",
        "-C",
        str(path),
        "-c",
        "user.name=uat",
        "-c",
        "user.email=uat@example.com",
        "commit",
        "--quiet",
        *(["--allow-empty"] if allow_empty else []),
        "-m",
        message,
    )


def origin() -> None:
    """The bare origin: `staging` holds the initiative folder the plan PR branches from, `main` the
    installed `.factory-runtime/` the deploy loop runs, as the User's product repo has."""
    run("git", "init", "--quiet", "--bare", "--initial-branch=staging", str(ORIGIN))
    seed = ROOT / "seed"
    run("git", "init", "--quiet", "--initial-branch=staging", str(seed))
    (seed / "README.md").write_text("the product\n", encoding="utf-8")
    (seed / ".ai-aftifacts/planning-artifacts").mkdir(parents=True)
    (seed / ".ai-aftifacts/planning-artifacts/epics.md").write_text(EPICS, encoding="utf-8")
    run("git", "-C", str(seed), "add", "--all")
    commit(seed, "the first commit")
    run("git", "-C", str(seed), "push", "--quiet", str(ORIGIN), "staging")
    deployed = seed / ".factory-runtime"
    left_out = ("__pycache__", "test_*.py") if INSTALLED else ("__pycache__",)
    shutil.copytree(RUNTIME, deployed, ignore=shutil.ignore_patterns(*left_out))
    shutil.rmtree(deployed / "config")
    shutil.copytree(HOME / "config", deployed / "config")
    (deployed / "VERSION").write_text("uat-3.6\n", encoding="utf-8")
    if INSTALLED:
        shutil.copytree(PROJECT / "skills", seed / ".claude/skills")
        (seed / "docs").mkdir()
        (seed / "docs/priorities.md").write_text(PRIORITIES, encoding="utf-8")
    run("git", "-C", str(seed), "add", "--all")
    commit(seed, "the installed Factory")
    run("git", "-C", str(seed), "push", "--quiet", str(ORIGIN), "staging:main")
    if INSTALLED:
        run("git", "-C", str(seed), "push", "--quiet", str(ORIGIN), "staging")
        return
    run("git", "-C", str(seed), "reset", "--quiet", "--hard", "HEAD~1")


def gate() -> None:
    """The gate clone, its `state/` worktree on `factory/state` and the runner's `merge/` worktree."""
    run("git", "clone", "--quiet", str(ORIGIN), str(HOME / "gate"))
    gate_clone = HOME / "gate"
    run("git", "-C", str(gate_clone), "worktree", "add", "--quiet", "--detach", "state", "origin/staging")
    state = gate_clone / "state"
    run("git", "-C", str(state), "checkout", "--quiet", "--orphan", "factory/state")
    run("git", "-C", str(state), "rm", "--quiet", "-r", "--force", ".")
    commit(state, "factory state", allow_empty=True)
    (state / ".factory").mkdir(parents=True, exist_ok=True)
    run("git", "-C", str(gate_clone), "worktree", "add", "--quiet", "--detach", "merge", "origin/staging")


def work() -> None:
    """The work clone and its `po` worktree on `plan/epic-3`; the case writes and pushes the plan."""
    work_clone = HOME / "work"
    run("git", "clone", "--quiet", "--no-checkout", str(ORIGIN), str(work_clone))
    run(
        "git",
        "-C",
        str(work_clone),
        "worktree",
        "add",
        "--quiet",
        "-b",
        "plan/epic-3",
        "po",
        "origin/staging",
    )
    # A product repo keeps its implementation records here; the case writes the plan into the folder.
    (work_clone / "po/.ai-aftifacts/implementation-artifacts").mkdir(parents=True, exist_ok=True)


def board() -> None:
    document = json.loads(json.dumps(BOARD))
    document["app_can_write"] = os.environ.get("UAT37_APP_REFUSED", "") != "1"
    (ROOT / "board-state.json").write_text(json.dumps(document, indent=2), encoding="utf-8")


def main() -> int:
    if ROOT.exists():
        # The deployed runtime is installed read-only, so the rebuild makes it writable first.
        subprocess.run(["chmod", "-R", "u+w", str(ROOT)], capture_output=True, check=False)
        shutil.rmtree(ROOT)
    for folder in (HOME / "registry", HOME / "logs", HOME / "bin", HOME / "meter"):
        folder.mkdir(parents=True)
    runtime()
    shims()
    origin()
    # The stand-in answers `commits/main` from `main_sha`, so it starts on the head of the origin's
    # `main`; TC-3.7-02's Given reads the head the first loop stored.
    main_head = run("git", "--git-dir", str(ORIGIN), "rev-parse", "main").stdout.strip()
    (ROOT / "gh-state.json").write_text(
        json.dumps({"next_pr": 42, "next_issue": 60, "next_comment": 3001, "main_sha": main_head}),
        "utf-8",
    )
    board()
    gate()
    work()
    print(f"home {HOME}\nruntime {RUNTIME}\norigin {ORIGIN}\nwork {HOME / 'work'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
