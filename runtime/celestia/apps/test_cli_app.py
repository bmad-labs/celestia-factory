import asyncio
import inspect
import io
import json
import logging
import os
import plistlib
import subprocess
import sys
import threading
import time
from contextlib import ExitStack, contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from celestia.apps import cli_app, runner_app
from celestia.apps.cli_app import main
from celestia.apps.runner_app import OutsideCalls, build_runner
from celestia.modules.auth.usecases.fakes import FakeAuth
from celestia.modules.auth.usecases.wait_for_login_code_usecase import (
    CODE_REJECTED,
    LOGGED_IN,
    LOGIN_ENDED,
    NOT_A_CODE,
    WAITING,
)
from celestia.modules.control.usecases.fakes import (
    FakeClaude,
    FakeClaudeInstall,
    FakeKeychain,
    FakePower,
    FakeSmokeTest,
)
from celestia.modules.github_writes.usecases.fakes import FakeGitHub
from celestia.modules.publishing.usecases.fakes import FakeAppToken, FakeGit
from celestia.modules.sessions.usecases.fakes import FakeProcess
from celestia.shared.api.impl import claude_auth_api
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.login_shell_env_api import LoginShellEnvApi
from celestia.shared.api.impl.macos_iterm_api import MacosItermApi
from celestia.shared.api.impl.macos_launchd_api import LAUNCHER, MacosLaunchdApi
from celestia.shared.api.impl.run_fakes import FakeRun
from celestia.shared.api.impl.runner_rpc_api import RUNNER_NOT_RUNNING
from celestia.shared.api.impl.system_clock_api import SystemClockApi
from celestia.shared.api.impl.tmux_cli_api import TmuxCliApi
from celestia.shared.config.fakes import install_config, set_key
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.shutdown import SessionShutdown, Shutdown, ShutdownPhase
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.shared.domain.types.smoke_check import FILE_CHANGED_WAKE
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.json_registry_repository import JsonRegistryRepository
from celestia.shared.files.repositories.json_stop_repository import JsonStopRepository
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.shared.transports.cli import runner_commands
from celestia.shared.transports.cli.iterm_view import TABS_NOT_SET
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError
from celestia.utils.response import Response

CLI_SCRIPT = Path(__file__).resolve().parent / "cli_app.py"
ALL_PRESENT = {
    "uv": "uv 0.11.21",
    "tmux": "tmux 3.6b",
    "git": "git version 2.54.0",
    "gh": "gh version 2.103.0",
}


class _NoRealView:
    """Stands in for the real tmux and iTerm2 implementations: a test that reaches them fails."""

    def __init__(self, *args, **kwargs):
        pass

    def has_session(self):
        raise AssertionError("inject a fake tmux: this test would run the real tmux")

    def view_attached(self):
        raise AssertionError("inject a fake tmux: this test would run the real tmux")

    def open_placeholder(self, tab, text):
        raise AssertionError("inject a fake tmux: this test would run the real tmux")

    def name_tabs_after_windows(self):
        raise AssertionError("inject a fake tmux: this test would run the real tmux")

    def open_window(self, command):
        raise AssertionError("inject a fake iTerm2: this test would run the real osascript")

    def tmux_settings(self):
        raise AssertionError("inject a fake iTerm2: this test would read the real iTerm2 settings")


@pytest.fixture(autouse=True)
def no_real_view(monkeypatch):
    monkeypatch.setattr(cli_app, "TmuxCliApi", _NoRealView)
    monkeypatch.setattr(cli_app, "MacosItermApi", _NoRealView)


def test_should_print_response_object_only_when_json_is_asked(capsys):
    # Arrange
    probe = ALL_PRESENT.get
    target = main

    # Act
    exit_code = target(["install-check", "--json", "--tools-only"], probe, install=FakeClaudeInstall())

    # Assert
    printed = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert printed["status"] == "ok"
    assert [tool["name"] for tool in printed["data"]["tools"]] == [
        "uv",
        "tmux",
        "git",
        "gh",
        f"claude ({cli_app.claude_tools(cli_app.CELESTIA_ROOT) / '2.1.308' / 'claude'})",
    ]


def test_should_exit_three_with_cf607_when_json_is_asked_and_a_tool_is_missing(capsys):
    # Arrange
    probe = (ALL_PRESENT | {"gh": None}).get
    target = main

    # Act
    exit_code = target(["install-check", "--json"], probe, install=FakeClaudeInstall())

    # Assert
    printed = json.loads(capsys.readouterr().out)
    assert exit_code == 3
    assert printed["code"] == "CF607"


def test_should_exit_three_with_cf614_naming_the_skill_and_the_product_when_install_check_runs_in_a_product(
    tmp_path, monkeypatch, capsys
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    (tmp_path / ".factory-runtime").mkdir()
    folder = tmp_path / ".claude" / "skills" / "factory-dev"
    folder.mkdir(parents=True)
    (folder / "SKILL.md").write_text(
        "---\nname: factory-dev\nrequires-skills: bmad-build-auto (fallback bmad-build)\n---\n",
        encoding="utf-8",
    )
    target = main

    # Act
    exit_code = target(["install-check", "--json"], ALL_PRESENT.get, install=FakeClaudeInstall())

    # Assert
    printed = json.loads(capsys.readouterr().out)
    assert exit_code == 3
    assert printed["code"] == "CF614"
    assert "bmad-build-auto" in printed["message"]
    assert str(tmp_path) in printed["message"]


def test_should_check_the_tools_only_when_install_check_runs_outside_a_product(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    target = main

    # Act
    exit_code = target(["install-check"], ALL_PRESENT.get, install=FakeClaudeInstall())
    printed = capsys.readouterr().out

    # Assert
    assert exit_code == 0
    assert "This folder is not a product; the tool check passed." in printed
    assert "Run install-check at the product root." in printed
    assert "npx celestia-factory install" not in printed


def test_should_name_the_skill_check_in_the_install_check_help(capsys):
    # Arrange
    target = main

    # Act
    with pytest.raises(SystemExit) as exited:
        target(["install-check", "--help"])
    help_text = capsys.readouterr().out

    # Assert
    assert exited.value.code == 0
    assert "Role skills" in help_text
    assert "--tools-only" in help_text


def test_should_print_plain_summary_when_json_is_not_asked(capsys):
    # Arrange
    probe = (ALL_PRESENT | {"uv": "uv 0.10.9"}).get
    target = main

    # Act
    exit_code = target(["install-check"], probe, install=FakeClaudeInstall())

    # Assert
    printed = capsys.readouterr().out
    assert exit_code == 3
    assert "uv: found 0.10.9, minimum 0.11, too old. Install: brew install uv" in printed


def test_should_exit_two_with_cf101_when_argument_is_unknown(capsys):
    # Arrange
    probe = ALL_PRESENT.get
    target = main

    # Act
    exit_code = target(["install-check", "--bogus", "--json"], probe)

    # Assert
    printed = json.loads(capsys.readouterr().out)
    assert exit_code == 2
    assert printed == {"status": "invalid", "code": "CF101", "message": "unrecognized arguments: --bogus"}


def test_should_print_message_only_when_argument_is_unknown_without_json(capsys):
    # Arrange
    probe = ALL_PRESENT.get
    target = main

    # Act
    exit_code = target(["install-check", "--bogus"], probe)

    # Assert
    assert exit_code == 2
    assert capsys.readouterr().out == "unrecognized arguments: --bogus\n"


def test_should_exit_one_with_cf999_when_check_raises(capsys):
    # Arrange
    def probe(name):
        raise RuntimeError("probe broke")

    target = main

    # Act
    exit_code = target(["install-check", "--json"], probe, install=FakeClaudeInstall())

    # Assert
    printed = json.loads(capsys.readouterr().out)
    assert exit_code == 1
    assert printed["code"] == "CF999"


def test_should_exit_three_with_cf607_when_script_runs_with_no_tools_on_path(tmp_path):
    # Arrange
    target = [sys.executable, str(CLI_SCRIPT), "install-check", "--json"]

    # Act
    completed = subprocess.run(
        target, capture_output=True, text=True, env={"PATH": str(tmp_path)}, check=False
    )

    # Assert
    assert completed.returncode == 3
    assert json.loads(completed.stdout)["code"] == "CF607"


# Relative to the test's working folder (tmp_path): macOS caps a socket path at 104 bytes.
HOME = FactoryHome(Path("h"))
ENVIRONMENT = {"FACTORY_HOME": "h"}
DEPLOYED_SHA = "b7e2c9d0a1f2e3d4c5b6a7980f1e2d3c4b5a6978"


def _record_deploy(folder, sha=DEPLOYED_SHA):
    """One recorded deploy of `folder/runtime/<sha>/`, so `start` writes its job without deploying."""
    apps = folder / "runtime" / sha / "celestia" / "apps"
    apps.mkdir(parents=True)
    (apps / "runner_app.py").write_text("")
    (folder / "registry").mkdir(parents=True, exist_ok=True)
    (folder / "registry" / "runtime.json").write_text(
        json.dumps({"sha": sha, "digest": "d" * 64, "deployed_at": "2026-12-05T00:00:00Z"})
    )


class FakeProcessTree:
    def ancestors(self, pid):
        return [pid, 1]


@contextmanager
def running_runner(config_directory=None, auth=None):
    """The runner app built with fake outside calls and a config, served on its own thread."""
    runner = build_runner(
        HOME,
        GitHubRepo("acme", "shop"),
        config_directory or Path("no-config"),
        OutsideCalls(
            FakeGit(),
            FakeProcessTree(),
            lambda config: FakeAppToken(),
            lambda token, renew, board_token: FakeGitHub(),
            FakeClaude(),
            auth or FakeAuth(),
            TmuxCliApi(lambda: "", FakeRun(lambda argv: (0, "", ""))),
            LoginShellEnvApi({}, FakeRun(lambda argv: (1, "", ""))),
            FakePower(),
            lambda records: SystemClockApi(records),
            FakeProcess(),
            FakeClaudeInstall(),
            FakeSmokeTest(),
            FakeKeychain(),
        ),
    )
    loop = asyncio.new_event_loop()
    stop = asyncio.Event()
    thread = threading.Thread(target=loop.run_until_complete, args=(runner.serve(stop),), daemon=True)
    thread.start()
    deadline = time.monotonic() + 5
    while not HOME.socket.exists() and time.monotonic() < deadline:
        time.sleep(0.01)
    assert HOME.socket.exists(), "the runner did not open its socket within 5 s"
    try:
        yield
    finally:
        loop.call_soon_threadsafe(stop.set)
        thread.join(5)
        loop.close()


class LaunchdStartingRunner:
    """Writes the real plist into a temp folder; `restart` serves the runner in-process instead of launchctl."""

    def __init__(self, folder, stack):
        self.plists = MacosLaunchdApi(folder)
        self.stack = stack
        self.restarted = []

    def write_plist(self, job):
        return self.plists.write_plist(job)

    def restart(self, label, plist):
        self.restarted.append(label)
        self.stack.enter_context(running_runner())


@pytest.fixture
def product_checkout(tmp_path, monkeypatch):
    """A git checkout whose origin is a github.com repo; nothing is fetched."""
    subprocess.run(["git", "init", "--quiet", str(tmp_path)], check=True)
    subprocess.run(
        ["git", "-C", str(tmp_path), "remote", "add", "origin", "https://github.com/acme/shop.git"],
        check=True,
    )
    monkeypatch.chdir(tmp_path)
    return tmp_path


def test_should_print_runner_not_running_and_exit_one_when_status_finds_no_runner(
    tmp_path, monkeypatch, capsys
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    target = main

    # Act
    exit_code = target(["status"], environment=ENVIRONMENT)

    # Assert
    assert exit_code == 1
    assert capsys.readouterr().out == "The Factory runner is not running; run the command again in a minute\n"


def test_should_print_cf601_object_when_status_finds_no_runner_and_json_is_asked(
    tmp_path, monkeypatch, capsys
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    target = main

    # Act
    exit_code = target(["status", "--json"], environment=ENVIRONMENT)

    # Assert
    assert exit_code == 1
    assert json.loads(capsys.readouterr().out)["code"] == "CF601"


def test_should_answer_stopped_with_exit_zero_when_no_runner_and_no_loaded_job(product_checkout, capsys):
    # Arrange
    class NoJob:
        def is_loaded(self, label):
            return False

    target = main

    # Act
    exit_code = target(["status"], environment=ENVIRONMENT, launchd=NoJob())

    # Assert
    assert exit_code == 0
    assert capsys.readouterr().out.splitlines()[0] == "Stopped. No Agent runs."


def test_should_print_summary_and_exit_zero_when_runner_answers_status(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    target = main

    # Act
    with running_runner():
        exit_code = target(["status"], environment=ENVIRONMENT)

    # Assert
    assert exit_code == 0
    assert capsys.readouterr().out.startswith("Running. No Agent runs yet.")


def test_should_exit_three_with_cf201_when_registered_session_asks_status(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    HOME.registry.mkdir(parents=True)
    JsonRegistryRepository(HOME.sessions_file).save(make_session("po", Role.PO, "s-po", os.getpid()))
    target = main

    # Act
    with running_runner():
        exit_code = target(["status", "--json"], environment=ENVIRONMENT)

    # Assert
    assert exit_code == 3
    assert json.loads(capsys.readouterr().out)["code"] == "CF201"


def test_should_check_the_layout_parts_in_the_checkout_when_the_start_names_no_blueprint(
    product_checkout, capsys, view
):
    # Arrange
    _record_deploy(product_checkout / "h")
    with ExitStack() as stack:
        launchd = LaunchdStartingRunner(product_checkout / "LaunchAgents", stack)
        target = main

        # Act
        exit_code = target(
            ["start"], environment=ENVIRONMENT, launchd=launchd, tmux=view["tmux"], iterm=view["iterm"]
        )

    # Assert
    # The runner got the checkout root; the scratch checkout holds no Blueprint part (CF604).
    assert exit_code == 3
    assert capsys.readouterr().out.startswith(f"The Blueprint at {product_checkout.resolve()} has no intent")


def test_should_write_plist_start_runner_and_send_start_when_runner_is_down(product_checkout, capsys, view):
    # Arrange
    _record_deploy(product_checkout / "h")
    with ExitStack() as stack:
        launchd = LaunchdStartingRunner(product_checkout / "LaunchAgents", stack)
        target = main

        # Act
        exit_code = target(
            ["start", "bp"], environment=ENVIRONMENT, launchd=launchd, tmux=view["tmux"], iterm=view["iterm"]
        )

    # Assert
    # The runner got the start with an absolute path; `bp` does not exist, so it is not a folder.
    assert exit_code == 2
    assert capsys.readouterr().out == f"control.start: {product_checkout / 'bp'} is not a folder\n"
    assert launchd.restarted == ["dev.celestia.acme-shop.runner"]
    plist = plistlib.loads(
        (product_checkout / "LaunchAgents" / "dev.celestia.acme-shop.runner.plist").read_bytes()
    )
    assert plist["KeepAlive"] is True
    assert plist["RunAtLoad"] is True
    assert plist["StandardErrorPath"] == str(product_checkout / "h" / "logs" / "runner.err.log")
    assert plist["ProgramArguments"][len(LAUNCHER) + 3] == str(
        product_checkout / "h" / "runtime" / DEPLOYED_SHA / "celestia" / "apps" / "runner_app.py"
    )
    assert plist["ProgramArguments"][-4:] == ["--home", str(product_checkout / "h"), "--repo", "acme/shop"]
    # A python.org build has no CA bundle, so the job carries the macOS roots for its GitHub calls.
    assert plist["EnvironmentVariables"]["SSL_CERT_FILE"] == "/etc/ssl/cert.pem"


def test_should_deploy_the_checkout_runtime_when_the_home_has_no_gate(
    product_checkout, tmp_path, monkeypatch, capsys, view
):
    # Arrange
    checkout = tmp_path / "checkout-runtime"
    apps = checkout / "celestia" / "apps"
    apps.mkdir(parents=True)
    (apps / "runner_app.py").write_text("")
    install_config(checkout / "config", "node")
    (checkout / "VERSION").write_text("0.1.0\n")
    monkeypatch.setattr(cli_app, "RUNTIME", checkout)
    with ExitStack() as stack:
        launchd = LaunchdStartingRunner(product_checkout / "LaunchAgents", stack)
        target = main

        # Act
        exit_code = target(
            ["start", "bp"], environment=ENVIRONMENT, launchd=launchd, tmux=view["tmux"], iterm=view["iterm"]
        )

    # Assert
    assert exit_code == 2
    record = json.loads((product_checkout / "h" / "registry" / "runtime.json").read_text())
    assert len(record["sha"]) == 40
    plist = plistlib.loads(
        (product_checkout / "LaunchAgents" / "dev.celestia.acme-shop.runner.plist").read_bytes()
    )
    assert plist["ProgramArguments"][len(LAUNCHER) + 3] == str(
        product_checkout / "h" / "runtime" / record["sha"] / "celestia" / "apps" / "runner_app.py"
    )


def test_should_list_and_ack_the_waiting_items_when_a_session_runs_inbox(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    HOME.registry.mkdir(parents=True, exist_ok=True)
    JsonRegistryRepository(HOME.sessions_file).save(
        make_session("po", Role.PO, "s-po", os.getpid(), status=SessionStatus.IDLE)
    )
    records = JsonlRecordRepository(
        HOME.factory_root, FileWriteJournal(HOME.write_journal), JsonschemaValidator()
    )
    for number, summary in enumerate(["First question.", "Second question."], start=1):
        fields = {
            "to": "po",
            "item": "help",
            "ref": "0199a6f0-0100-7000-8000-000000000100",
            "summary": summary,
        }
        records.append(
            inbox_log("po"),
            Record.create("architect", "inbox.item", f"architect:inbox:{number}", fields, datetime.now(UTC)),
        )
    target = main

    # Act
    with running_runner():
        exit_code = target(["inbox"], environment=ENVIRONMENT, source=io.StringIO("{}"))
    printed = json.loads(capsys.readouterr().out)

    # Assert
    assert exit_code == 0
    items = printed["data"]["items"]
    assert [item["summary"] for item in items] == ["First question.", "Second question."]
    acked = [record for record in records.records(inbox_log("po")) if record.kind == "inbox.acked"]
    assert [record.fields["items"] for record in acked] == [[item["id"] for item in items]]


def test_should_exit_three_with_cf207_when_inbox_runs_outside_a_session(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    target = main

    # Act
    with running_runner():
        exit_code = target(["inbox"], environment=ENVIRONMENT, source=io.StringIO("{}"))

    # Assert
    assert exit_code == 3
    assert json.loads(capsys.readouterr().out)["code"] == "CF207"


def test_should_exit_two_with_cf101_when_the_inbox_input_is_not_one_object(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    target = main

    # Act
    exit_code = target(["inbox"], environment=ENVIRONMENT, source=io.StringIO("[1, 2]"))

    # Assert
    assert exit_code == 2
    printed = json.loads(capsys.readouterr().out)
    assert (printed["code"], printed["message"]) == ("CF101", "The inbox input must be one JSON object")


def test_should_read_no_input_when_stdin_is_a_terminal(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    target = main

    class Terminal(io.StringIO):
        def isatty(self):
            return True

        def read(self, *arguments):
            raise AssertionError("a hand-run celestia inbox must not read a terminal")

    # Act
    with running_runner():
        exit_code = target(["inbox"], environment=ENVIRONMENT, source=Terminal())

    # Assert
    assert exit_code == 3
    assert json.loads(capsys.readouterr().out)["code"] == "CF207"


def test_should_answer_with_cf207_when_inbox_gets_an_open_silent_stdin(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    read_fd, write_fd = os.pipe()  # the write end stays open: no data, no EOF, the shell's socket

    class SilentStdin(io.StringIO):
        """An open stdin with no data, like Claude Code gives a command that holds `<`."""

        def fileno(self):
            return read_fd

        def read(self, *arguments):
            raise AssertionError("celestia inbox must not read an open silent stdin")

    target = main

    try:
        # Act
        with running_runner():
            exit_code = target(["inbox"], environment=ENVIRONMENT, source=SilentStdin())
    finally:
        os.close(read_fd)
        os.close(write_fd)

    # Assert
    assert exit_code == 3
    assert json.loads(capsys.readouterr().out)["code"] == "CF207"


def test_should_exit_two_with_cf101_when_status_runs_outside_a_github_checkout(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    target = main

    # Act
    exit_code = target(["status", "--json"], environment={})

    # Assert
    assert exit_code == 2
    assert json.loads(capsys.readouterr().out)["code"] == "CF101"


def test_should_wait_the_start_answer_timeout_only_when_start_calls_the_runner(
    product_checkout, monkeypatch, view
):
    # Arrange
    timeouts = []

    class RecordingRunner:
        def __init__(self, socket_path, answer_timeout=None):
            self.answer_timeout = answer_timeout

        def is_running(self):
            return True

        def call(self, method, params):
            timeouts.append((method, self.answer_timeout))
            if method == "control.status":
                return {
                    "status": "ok",
                    "code": "CF000",
                    "message": "Done",
                    "data": {"state": "stopped", "summary": "Stopped. No Agent runs."},
                }
            return {"status": "ok", "code": "CF000", "message": "Done", "data": {"summary": "ok"}}

    monkeypatch.setattr(cli_app, "RunnerRpcApi", RecordingRunner)
    target = main

    # Act
    target(["status"], environment=ENVIRONMENT)
    target(["start", "bp"], environment=ENVIRONMENT, tmux=view["tmux"], iterm=view["iterm"])
    target(["stop"], environment=ENVIRONMENT, launchd=RecordingLaunchd())

    # Assert
    assert timeouts == [
        ("control.status", None),
        ("control.start", timedelta(minutes=14, seconds=52)),
        ("control.stop", None),
        ("control.status", timedelta(seconds=2)),
    ]


ATTACH = "tmux -L celestia -CC attach -d -t factory"
# A login shell gives tmux the tty that a bare AppleScript command lacks.
OPEN_SCRIPT = f'tell application "iTerm2" to create window with default profile command "sh -lc \'{ATTACH}\'"'
STARTED = {"status": "ok", "code": "CF000", "message": "Done", "data": {"summary": "Started."}}


def _runner_answering(answer):
    """A RunnerRpcApi stand-in that is up and answers every call with `answer`."""

    class AnsweringRunner:
        def __init__(self, socket_path, answer_timeout=None):
            pass

        def is_running(self):
            return True

        def call(self, method, params):
            return answer

    return AnsweringRunner


@pytest.fixture
def view(tmp_path):
    """Real tmux and iTerm2 implementations on one fake `run`; nothing runs."""
    (tmp_path / "bin").mkdir()
    tmux = tmp_path / "bin" / "tmux"
    tmux.write_text("#!/bin/sh\nexit 99\n")
    tmux.chmod(0o755)
    (tmp_path / "iTerm.app").mkdir()
    # D26's pair: the two tmux windows land as two tabs of the one attaching window.
    tabs_set = plistlib.dumps({"OpenTmuxWindowsIn": 2, "AutoHideTmuxClientSession": True}).decode()
    scripts = []

    def answer(argv):
        if argv[0] == "osascript":
            scripts.append(Path(argv[1]).read_text())
            return (0, "", "")
        if "list-clients" in argv:
            # A live control client, so a successful open's attach wait returns at once.
            return (0, "1\n", "")
        if "new-window" in argv:
            return (0, "%9 999\n", "")
        if argv[0] == "defaults":
            return (0, tabs_set, "")
        if argv[0] == "plutil":
            return (0, "3.7.3\n", "")
        return (0, "", "")

    mock_run = FakeRun(answer)
    return {
        "tmux": TmuxCliApi(lambda: str(tmp_path / "bin"), mock_run),
        "iterm": MacosItermApi(tmp_path / "iTerm.app", mock_run, script_folder=tmp_path),
        "run": mock_run,
        "scripts": scripts,
        "tmux_binary": str(tmux),
    }


def _config(folder, open_on_start):
    folder.mkdir(exist_ok=True)
    (folder / "factory.toml").write_text(f"open_iterm_on_start = {str(open_on_start).lower()}\n")
    return folder


def test_should_open_the_iterm2_view_after_an_ok_start_when_the_switch_is_on(
    product_checkout, monkeypatch, capsys, view
):
    # Arrange
    monkeypatch.setattr(cli_app, "RunnerRpcApi", _runner_answering(STARTED))
    config = _config(product_checkout / "config", open_on_start=True)
    target = main

    # Act
    exit_code = target(
        ["start", "bp"],
        environment=ENVIRONMENT,
        tmux=view["tmux"],
        iterm=view["iterm"],
        config_directory=config,
    )

    # Assert
    assert exit_code == 0
    assert view["run"].argvs[0] == [view["tmux_binary"], "-L", "celestia", "has-session", "-t", "factory"]
    assert OPEN_SCRIPT in view["scripts"]
    assert capsys.readouterr().out == "Started. Opened the Factory view in iTerm2 (Factory and Labs tabs).\n"


def test_should_skip_the_view_after_a_start_when_the_switch_is_off(
    product_checkout, monkeypatch, capsys, view
):
    # Arrange
    monkeypatch.setattr(cli_app, "RunnerRpcApi", _runner_answering(STARTED))
    config = _config(product_checkout / "config", open_on_start=False)
    target = main

    # Act
    exit_code = target(
        ["start", "bp"],
        environment=ENVIRONMENT,
        tmux=view["tmux"],
        iterm=view["iterm"],
        config_directory=config,
    )

    # Assert
    assert exit_code == 0
    assert view["run"].calls == []
    assert capsys.readouterr().out == "Started.\n"


def test_should_skip_the_view_when_the_start_is_refused(product_checkout, monkeypatch, capsys, view):
    # Arrange
    refused = {"status": "refused", "code": "CF604", "message": "budget_usd_per_day is empty"}
    monkeypatch.setattr(cli_app, "RunnerRpcApi", _runner_answering(refused))
    config = _config(product_checkout / "config", open_on_start=True)
    target = main

    # Act
    exit_code = target(
        ["start", "bp"],
        environment=ENVIRONMENT,
        tmux=view["tmux"],
        iterm=view["iterm"],
        config_directory=config,
    )

    # Assert
    assert exit_code == 3
    assert view["run"].calls == []


def test_should_open_the_view_without_the_runner_when_open_is_run(tmp_path, monkeypatch, capsys, view):
    # Arrange
    monkeypatch.chdir(tmp_path)
    target = main

    # Act
    exit_code = target(["open", "--json"], environment={}, tmux=view["tmux"], iterm=view["iterm"])

    # Assert
    assert exit_code == 0
    assert OPEN_SCRIPT in view["scripts"]
    assert json.loads(capsys.readouterr().out) == {
        "status": "ok",
        "code": "CF000",
        "message": "Done",
        "data": {"summary": "Opened the Factory view in iTerm2 (Factory and Labs tabs)."},
    }


def test_should_print_the_setting_paths_and_exit_zero_when_the_tab_pair_is_off(
    tmp_path, monkeypatch, capsys, view
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    pair_off = plistlib.dumps({"OpenTmuxWindowsIn": 1, "AutoHideTmuxClientSession": False}).decode()

    def answer(argv):
        if "list-clients" in argv:
            # A live control client, so a successful open's attach wait returns at once.
            return (0, "1\n", "")
        if "new-window" in argv:
            return (0, "%9 999\n", "")
        if argv[0] == "defaults":
            return (0, pair_off, "")
        return (0, "3.7.3\n", "")

    view["run"].respond = answer
    target = main

    # Act
    exit_code = target(["open"], environment={}, tmux=view["tmux"], iterm=view["iterm"])

    # Assert
    assert exit_code == 0
    printed = capsys.readouterr().out
    assert printed == f"Opened the Factory view in iTerm2, but {TABS_NOT_SET}\n"
    assert "iTerm2 → Settings → General → tmux" in printed
    assert "'Open tmux windows as tabs in the attaching window'" in printed
    assert "'Automatically bury the tmux client session after connecting'" in printed
    assert printed.endswith("Quit iTerm2 and open it again, then run: celestia open.\n")
    assert f"Then run: {ATTACH}" not in printed
    assert any(argv[0] == "osascript" and argv[1] != "-e" for argv in view["run"].argvs)


def test_should_answer_cf613_with_one_sentence_and_exit_one_when_macos_refuses_the_automation(
    tmp_path, monkeypatch, capsys, view
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    refused = "execution error: Not authorized to send Apple events to iTerm2. (-1743)"
    view["run"].respond = lambda argv: (1, "", refused) if argv[0] == "osascript" else (0, "", "")
    target = main

    # Act
    exit_code = target(["open", "--json"], environment={}, tmux=view["tmux"], iterm=view["iterm"])

    # Assert
    assert exit_code == 1
    printed = json.loads(capsys.readouterr().out)
    assert printed["code"] == "CF613"
    assert printed["message"] == f"Open the Factory view with: {ATTACH} (iTerm2 refused the command)."
    assert "tell application" not in printed["message"]
    assert "syntax error" not in printed["message"]


def test_should_print_one_sentence_and_exit_one_when_the_open_is_refused(tmp_path, monkeypatch, capsys, view):
    # Arrange
    monkeypatch.chdir(tmp_path)
    view["run"].respond = lambda argv: (1, "", "refused") if argv[0] == "osascript" else (0, "", "")
    target = main

    # Act
    exit_code = target(["open"], environment={}, tmux=view["tmux"], iterm=view["iterm"])

    # Assert
    assert exit_code == 1
    assert capsys.readouterr().out == (
        f"Open the Factory view with: {ATTACH} (iTerm2 refused the command).\n"
    )


def test_should_print_attach_command_and_exit_zero_when_iterm2_is_missing(
    tmp_path, monkeypatch, capsys, view
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    iterm = MacosItermApi(tmp_path / "Applications" / "iTerm.app", view["run"])
    target = main

    # Act
    exit_code = target(["open"], environment={}, tmux=view["tmux"], iterm=iterm)

    # Assert
    assert exit_code == 0
    assert ["osascript", "-e", OPEN_SCRIPT] not in view["run"].argvs
    assert OPEN_SCRIPT not in view["scripts"]
    assert capsys.readouterr().out == f"Open the Factory view with: {ATTACH} (iTerm2 is not installed).\n"


def test_should_keep_the_start_at_exit_zero_when_the_view_cannot_open(
    product_checkout, tmp_path, monkeypatch, capsys, view
):
    # Arrange
    monkeypatch.setattr(cli_app, "RunnerRpcApi", _runner_answering(STARTED))
    config = _config(product_checkout / "config", open_on_start=True)
    iterm = MacosItermApi(tmp_path / "Applications" / "iTerm.app", view["run"])
    target = main

    # Act
    exit_code = target(
        ["start", "bp"],
        environment=ENVIRONMENT,
        tmux=view["tmux"],
        iterm=iterm,
        config_directory=config,
    )

    # Assert
    assert exit_code == 0
    assert capsys.readouterr().out == (
        f"Started. Open the Factory view with: {ATTACH} (iTerm2 is not installed).\n"
    )


def test_should_keep_the_started_sentence_and_exit_zero_when_the_started_view_is_refused(
    product_checkout, monkeypatch, capsys, view
):
    # Arrange
    monkeypatch.setattr(cli_app, "RunnerRpcApi", _runner_answering(STARTED))
    config = _config(product_checkout / "config", open_on_start=True)
    view["run"].respond = lambda argv: (1, "", "refused") if argv[0] == "osascript" else (0, "", "")
    target = main

    # Act
    exit_code = target(
        ["start", "bp"],
        environment=ENVIRONMENT,
        tmux=view["tmux"],
        iterm=view["iterm"],
        config_directory=config,
    )

    # Assert
    assert exit_code == 0
    assert capsys.readouterr().out == (
        f"Started. CF613: Open the Factory view with: {ATTACH} (iTerm2 refused the command).\n"
    )


def test_should_keep_started_and_exit_zero_when_the_tmux_view_check_raises(
    product_checkout, monkeypatch, capsys, view
):
    # Arrange
    monkeypatch.setattr(cli_app, "RunnerRpcApi", _runner_answering(STARTED))
    config = _config(product_checkout / "config", open_on_start=True)

    def answer(argv):
        if "list-clients" in argv:
            raise OSError("tmux did not answer")
        if argv[0] == "osascript":
            return (0, "true\n", "")
        return (0, "", "")

    view["run"].respond = answer
    target = main

    # Act
    exit_code = target(
        ["start", "bp"],
        environment=ENVIRONMENT,
        tmux=view["tmux"],
        iterm=view["iterm"],
        config_directory=config,
    )

    # Assert
    assert exit_code == 0
    assert capsys.readouterr().out == (
        "Started. CF613: Open the Factory view with: "
        f"{ATTACH} (tmux list-clients did not run: tmux did not answer).\n"
    )


def test_should_read_the_switch_from_the_folder_the_runner_loads_when_no_folder_is_passed():
    # Arrange
    target = main

    # Act
    default = inspect.signature(target).parameters["config_directory"].default

    # Assert
    assert default == runner_app.RUNTIME / "config"


class RecordingLaunchd:
    """A `LaunchdApi` that records the plists it is given and the jobs it boots out; nothing runs."""

    def __init__(self):
        self.booted = []

    def write_plist(self, job):
        return Path(f"/tmp/{job.label}.plist")

    def restart(self, label, plist):
        raise AssertionError("a stop must not start a job")

    def bootout(self, label):
        self.booted.append(label)


def test_should_print_the_paused_summary_when_a_runner_answers_pause(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    HOME.registry.mkdir(parents=True, exist_ok=True)
    target = main

    # Act
    with running_runner():
        exit_code = target(["pause"], environment=ENVIRONMENT)
    printed = capsys.readouterr().out

    # Assert
    assert exit_code == 0
    assert printed.startswith("Paused.")
    control = json.loads((HOME.factory_root / "control.json").read_text())
    assert control["paused"] is True


def test_should_print_json_when_pause_is_asked_with_json(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    HOME.registry.mkdir(parents=True, exist_ok=True)
    target = main

    # Act
    with running_runner():
        exit_code = target(["pause", "--json"], environment=ENVIRONMENT)
    printed = json.loads(capsys.readouterr().out)

    # Assert
    assert exit_code == 0
    assert (printed["status"], printed["data"]["state"]) == ("ok", "paused")


def test_should_clear_the_pause_when_resume_runs(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    HOME.registry.mkdir(parents=True, exist_ok=True)
    target = main

    # Act
    with running_runner():
        target(["pause"], environment=ENVIRONMENT)
        capsys.readouterr()
        exit_code = target(["resume"], environment=ENVIRONMENT)
    printed = capsys.readouterr().out

    # Assert
    assert exit_code == 0
    assert printed.startswith("Running again.")
    assert json.loads((HOME.factory_root / "control.json").read_text())["paused"] is False


def test_should_set_and_clear_the_hold_when_hold_runs(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    HOME.registry.mkdir(parents=True, exist_ok=True)
    target = main

    # Act
    with running_runner():
        held = target(["hold", "review-lead"], environment=ENVIRONMENT)
        released = target(["hold", "review-lead", "--off"], environment=ENVIRONMENT)
    printed = capsys.readouterr().out

    # Assert
    assert (held, released) == (0, 0)
    assert "is on hold." in printed and "is released." in printed
    assert json.loads((HOME.factory_root / "control.json").read_text())["holds"] == []


def test_should_send_clear_draft_alone_when_hold_runs_with_clear_draft(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    HOME.registry.mkdir(parents=True, exist_ok=True)
    calls = []

    def fake_call(runner, method, params):
        calls.append((method, params))
        return Response.ok("Done", {"summary": "Albedo's draft was cleared."})

    monkeypatch.setattr(cli_app, "call_runner", fake_call)
    target = main

    # Act
    exit_code = target(["hold", "lab-1-dev", "--clear-draft"], environment=ENVIRONMENT)

    # Assert
    assert exit_code == 0
    assert calls == [("control.hold", {"agent_id": "lab-1-dev", "clear_draft": True})]


def test_should_boot_the_job_out_after_the_stop_answers_stopped(product_checkout, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(product_checkout)
    HOME.registry.mkdir(parents=True, exist_ok=True)
    launchd = RecordingLaunchd()
    target = main

    # Act
    with running_runner():
        exit_code = target(["stop"], environment=ENVIRONMENT, launchd=launchd)
    captured = capsys.readouterr()

    # Assert
    assert exit_code == 0
    assert captured.out.startswith("Stopped.")
    assert captured.err == ""
    assert launchd.booted == ["dev.celestia.acme-shop.runner"]


def test_should_report_the_final_save_and_mark_the_stop_step(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    HOME.registry.mkdir(parents=True, exist_ok=True)
    JsonRegistryRepository(HOME.sessions_file).save(
        make_session("po", Role.PO, "s-po", os.getpid(), status=SessionStatus.IDLE)
    )
    stops = JsonStopRepository(HOME.stop_file)
    stops.save(
        Shutdown(
            stopping=True,
            started_at=datetime.now(UTC),
            sessions=(SessionShutdown("po", ShutdownPhase.NOTICE, datetime.now(UTC)),),
        )
    )
    target = main

    # Act
    with running_runner():
        exit_code = target(["final-save"], environment=ENVIRONMENT, source=io.StringIO("{}"))
    printed = capsys.readouterr().out

    # Assert
    assert exit_code == 0
    assert printed == "Done\n"
    assert stops.read().session("po").final_save_at is not None


class RecordingRunner:
    """`RunnerApi` that answers one response and records every method and params it was given."""

    def __init__(self, result):
        self.result = result
        self.calls = []

    def is_running(self):
        return True

    def call(self, method, params):
        self.calls.append((method, params))
        return self.result


def test_should_print_the_contract_from_the_api_when_a_command_help_runs_without_a_runner(
    tmp_path, monkeypatch, capsys
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    target = main

    # Act
    exit_code = target(["records", "tail", "--help"], environment={})

    # Assert
    printed = capsys.readouterr().out
    assert exit_code == 0
    assert printed.startswith("celestia records tail — agent.records.tail")
    assert '"record"' in printed
    assert "CF103" in printed


def test_should_send_the_flags_as_the_params_of_the_agent_method_when_a_command_runs(
    tmp_path, monkeypatch, capsys
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    fake = RecordingRunner({"status": "ok", "code": "CF000", "message": "Done", "data": {"records": []}})
    monkeypatch.setattr(cli_app, "RunnerRpcApi", lambda *arguments, **named: fake)
    target = main

    # Act
    exit_code = target(
        ["records", "tail", "--record", "diary", "--agent-id", "lab-1-dev", "--n", "5"],
        environment=ENVIRONMENT,
        source=io.StringIO(""),
    )

    # Assert
    assert fake.calls == [("agent.records.tail", {"record": "diary", "agent_id": "lab-1-dev", "n": 5})]
    assert json.loads(capsys.readouterr().out)["status"] == "ok"
    assert exit_code == 0


def test_should_send_the_flags_and_not_the_stdin_object_when_both_are_given(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    fake = RecordingRunner({"status": "ok", "code": "CF000", "message": "Done", "data": {}})
    monkeypatch.setattr(cli_app, "RunnerRpcApi", lambda *arguments, **named: fake)
    target = main

    # Act
    target(
        ["records", "tail", "--record", "diary"],
        environment=ENVIRONMENT,
        source=io.StringIO('{"record": "memory", "n": 2}'),
    )

    # Assert
    assert fake.calls == [("agent.records.tail", {"record": "diary"})]
    capsys.readouterr()


def test_should_exit_two_with_cf101_when_an_agent_command_flag_is_unknown(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    target = main

    # Act
    exit_code = target(
        ["records", "tail", "--record-name", "diary"], environment=ENVIRONMENT, source=io.StringIO("")
    )

    # Assert
    printed = json.loads(capsys.readouterr().out)
    assert exit_code == 2
    assert printed["code"] == "CF101"
    assert "--record-name is not a field of celestia records tail" in printed["message"]


class ScriptedRunner:
    """`RunnerApi` that answers one scripted response per call and records the method names."""

    def __init__(self, responses):
        self.responses = list(responses)
        self.methods = []

    def is_running(self):
        return True

    def call(self, method, params):
        self.methods.append(method)
        return self.responses.pop(0)


class StopClock:
    """A monotonic clock that starts at a real Mac's uptime, so a printed wait must subtract the start."""

    def __init__(self):
        self.now = 1000.0

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.now += seconds


STOP_OK = {
    "status": "ok",
    "code": "CF000",
    "message": "Done",
    "data": {"state": "running", "summary": "Stopping."},
}
STILL_RUNNING = {
    "status": "ok",
    "code": "CF000",
    "message": "Done",
    "data": {"state": "running", "summary": "Stopping."},
}
STOPPED = {
    "status": "ok",
    "code": "CF000",
    "message": "Done",
    "data": {"state": "stopped", "summary": "Stopped."},
}


def _stop_target(responses, saving=lambda: ()):
    clock = StopClock()
    runner = ScriptedRunner(responses)
    launchd = RecordingLaunchd()
    result = runner_commands.stop(
        runner,
        launchd,
        "dev.celestia.acme-shop.runner",
        saving=saving,
        watch=runner_commands.StopWatch(
            limit=timedelta(seconds=3),
            poll=1.0,
            monotonic=clock.monotonic,
            sleep=clock.sleep,
        ),
    )
    return result, runner, launchd


def _stop_with_fake_clock(monkeypatch):
    """`cli_app.stop` with its real body and a scripted clock: the CLI keeps its wiring and its stream."""
    clock = StopClock()
    watch = runner_commands.StopWatch(
        limit=timedelta(seconds=30),
        poll=1.0,
        monotonic=clock.monotonic,
        sleep=clock.sleep,
    )

    def stop_with_watch(runner, launchd, label, *, saving, poll_runner=None):
        return runner_commands.stop(
            runner, launchd, label, saving=saving, poll_runner=poll_runner, watch=watch
        )

    monkeypatch.setattr(cli_app, "stop", stop_with_watch)


def test_should_boot_the_job_out_only_after_the_status_answers_stopped():
    # Arrange
    responses = [STOP_OK, STILL_RUNNING, STOPPED]

    # Act
    result, runner, launchd = _stop_target(responses)

    # Assert
    assert result.data["summary"] == "Stopped."
    assert launchd.booted == ["dev.celestia.acme-shop.runner"]
    assert runner.methods == ["control.stop", "control.status", "control.status"]


def test_should_keep_the_job_loaded_and_answer_cf601_when_the_stop_never_finishes():
    # Arrange
    responses = [STOP_OK, *[STILL_RUNNING] * 10]

    # Act
    result, _, launchd = _stop_target(responses, saving=lambda: ("po", "architect"))

    # Assert
    assert launchd.booted == []
    assert result.to_dict()["code"] == "CF601"
    assert "still stopping after 3 s" in result.message
    assert "Still saving: po, architect." in result.message


def test_should_answer_cf601_when_launchd_refuses_the_bootout():
    # Arrange
    class Refusing(RecordingLaunchd):
        def bootout(self, label):
            raise FactoryError(ErrorCode.RUNNER_UNAVAILABLE, "launchd said no")

    runner = ScriptedRunner([STOP_OK, STOPPED])
    target = runner_commands.stop(
        runner,
        Refusing(),
        "label",
        saving=lambda: (),
        watch=runner_commands.StopWatch(limit=timedelta(seconds=3), poll=1.0),
    )

    # Act
    result = target

    # Assert
    assert (result.to_dict()["code"], result.message) == ("CF601", "launchd said no")


def test_should_read_the_saving_agents_from_stop_json_when_the_cli_builds_its_list(tmp_path):
    # Arrange
    home = FactoryHome(tmp_path / "home")
    home.registry.mkdir(parents=True)
    now = datetime.now(UTC)
    JsonStopRepository(home.stop_file).save(
        Shutdown(
            stopping=True,
            started_at=now,
            sessions=(
                SessionShutdown("po", ShutdownPhase.NOTICE, now),
                SessionShutdown("architect", ShutdownPhase.NOTICE, now, final_save_at=now),
            ),
        )
    )
    target = cli_app._saving

    # Act
    result = target(home)

    # Assert
    assert result == ("po",)


def test_should_read_no_state_when_the_stop_record_is_missing(tmp_path):
    # Arrange
    target = cli_app._saving

    # Act
    result = target(FactoryHome(tmp_path / "home"))

    # Assert
    assert result is None


def test_should_count_the_agents_from_stop_json_on_the_cli_progress_line(
    product_checkout, monkeypatch, capsys
):
    # Arrange
    monkeypatch.chdir(product_checkout)
    HOME.registry.mkdir(parents=True, exist_ok=True)
    now = datetime.now(UTC)
    JsonStopRepository(HOME.stop_file).save(
        Shutdown(
            stopping=True,
            started_at=now,
            sessions=(
                SessionShutdown("po", ShutdownPhase.NOTICE, now),
                SessionShutdown("architect", ShutdownPhase.NOTICE, now),
            ),
        )
    )
    runner = ScriptedRunner([STOP_OK, *[STILL_RUNNING] * 5, STOPPED])
    launchd = RecordingLaunchd()
    monkeypatch.setattr(cli_app, "RunnerRpcApi", lambda *arguments, **named: runner)
    _stop_with_fake_clock(monkeypatch)
    target = main

    # Act
    exit_code = target(["stop"], environment=ENVIRONMENT, launchd=launchd)
    captured = capsys.readouterr()

    # Assert
    assert exit_code == 0
    assert "2 Agents are still saving" in captured.err
    assert captured.out == "Stopped.\n"
    assert "Waited" not in captured.out
    assert launchd.booted == ["dev.celestia.acme-shop.runner"]


def test_should_print_only_the_response_object_when_a_stop_progresses_with_json(
    product_checkout, monkeypatch, capsys
):
    # Arrange
    monkeypatch.chdir(product_checkout)
    HOME.registry.mkdir(parents=True, exist_ok=True)
    runner = ScriptedRunner([STOP_OK, *[STILL_RUNNING] * 5, STOPPED])
    monkeypatch.setattr(cli_app, "RunnerRpcApi", lambda *arguments, **named: runner)
    _stop_with_fake_clock(monkeypatch)
    target = main

    # Act
    exit_code = target(["stop", "--json"], environment=ENVIRONMENT, launchd=RecordingLaunchd())
    captured = capsys.readouterr()

    # Assert
    assert exit_code == 0
    assert json.loads(captured.out)["data"]["state"] == "stopped"
    assert captured.out.count("\n") == 1
    assert "Waited" not in captured.out
    assert "Waited" in captured.err


def test_should_read_the_shutdown_state_without_claiming_no_agent_saves_when_the_record_does_not_read(
    product_checkout, monkeypatch, capsys
):
    # Arrange
    monkeypatch.chdir(product_checkout)
    HOME.registry.mkdir(parents=True, exist_ok=True)
    HOME.stop_file.write_text("{not a stop", encoding="utf-8")
    runner = ScriptedRunner([STOP_OK, *[STILL_RUNNING] * 5, STOPPED])
    monkeypatch.setattr(cli_app, "RunnerRpcApi", lambda *arguments, **named: runner)
    _stop_with_fake_clock(monkeypatch)
    target = main

    # Act
    exit_code = target(["stop"], environment=ENVIRONMENT, launchd=RecordingLaunchd())
    captured = capsys.readouterr()

    # Assert
    assert exit_code == 0
    assert "Reading the shutdown state" in captured.err
    assert "No Agent is saving now" not in captured.err


def test_should_run_the_pinned_smoke_test_and_print_each_check_when_smoke_test_is_asked(capsys):
    # Arrange
    target = main

    # Act
    exit_code = target(["smoke-test"], smoke=FakeSmokeTest())

    # Assert
    printed = capsys.readouterr().out
    assert exit_code == 0
    assert printed.splitlines()[0].startswith("settings-hooks: ok.")
    assert "passed all" in printed.splitlines()[-1]


def test_should_exit_one_with_cf606_naming_the_check_when_the_smoke_test_fails(capsys):
    # Arrange
    target = main

    # Act
    exit_code = target(["smoke-test", "--json"], smoke=FakeSmokeTest(failing=FILE_CHANGED_WAKE))

    # Assert
    printed = json.loads(capsys.readouterr().out)
    assert exit_code == 1
    assert printed["code"] == "CF606"
    assert "failed at file-changed-wake" in printed["message"]


def _login_config(tmp_path):
    """A valid config whose `open_browser` is false, so a test never opens a real browser."""
    config = install_config(tmp_path / "config", "node")
    set_key(config, "open_browser", "false")
    return config


def test_should_print_the_login_state_when_the_user_runs_auth(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    config = _login_config(tmp_path)
    auth = FakeAuth(logged_in=False)

    # Act
    with running_runner(config, auth):
        exit_code = main(["auth"], environment=ENVIRONMENT, config_directory=config)

    # Assert
    assert exit_code == 0
    assert capsys.readouterr().out == "Claude Code is not logged in; run `celestia login`.\n"


def test_should_answer_the_signed_in_state_and_exit_zero_when_auth_runs_with_no_runner(
    tmp_path, monkeypatch, capsys
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    config = tmp_path / "config"
    config.mkdir()
    (config / "factory.toml").write_text('claude_code_version = "2.1.307"\n', encoding="utf-8")
    auth = FakeAuth(logged_in=True)
    target = main

    # Act
    exit_code = target(["auth", "--json"], environment=ENVIRONMENT, config_directory=config, auth=auth)

    # Assert
    printed = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert printed["code"] == "CF000"
    assert printed["data"]["state"] == "verified"
    assert auth.statuses == 1
    assert auth.pins == ["2.1.307"]
    assert auth.starts == 0


def test_should_answer_cf612_naming_celestia_start_and_no_url_when_auth_runs_with_no_runner_and_no_sign_in(
    tmp_path, monkeypatch, capsys
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    config = tmp_path / "config"
    login_file = HOME.login_file
    login_file.parent.mkdir(parents=True)
    stale = b'{"url":"https://claude.com/cai/oauth/authorize?state=stale"}\n'
    login_file.write_bytes(stale)
    auth = FakeAuth(logged_in=False)
    target = main

    # Act
    exit_code = target(["auth", "--json"], environment=ENVIRONMENT, config_directory=config, auth=auth)

    # Assert
    printed = json.loads(capsys.readouterr().out)
    assert exit_code == 3
    assert printed["code"] == "CF612"
    assert "celestia start" in printed["message"]
    assert "http" not in printed["message"]
    assert "--code" not in printed["message"]
    assert "url" not in printed
    assert login_file.read_bytes() == stale
    assert auth.starts == 0


def test_should_answer_from_the_runner_and_read_no_status_locally_when_a_runner_runs(
    tmp_path, monkeypatch, capsys
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    config = _login_config(tmp_path)
    local_auth = FakeAuth(logged_in=False)
    target = main

    # Act
    with running_runner(config, FakeAuth(logged_in=True)):
        exit_code = target(
            ["auth", "--json"], environment=ENVIRONMENT, config_directory=config, auth=local_auth
        )

    # Assert
    printed = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert printed["data"]["state"] == "verified"
    assert local_auth.statuses == 0


def test_should_answer_cf607_naming_celestia_start_when_auth_runs_with_no_runner_and_no_claude(
    tmp_path, monkeypatch, capsys
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    config = tmp_path / "config"
    target = main

    # Act
    exit_code = target(["auth", "--json"], environment=ENVIRONMENT, config_directory=config)

    # Assert
    printed = json.loads(capsys.readouterr().out)
    assert exit_code == 3
    assert printed["code"] == "CF607"
    assert "celestia start" in printed["message"]
    assert "install-check" not in printed["message"]


@pytest.mark.parametrize("failure", ["bad-json", "timeout"])
def test_should_answer_cf999_naming_celestia_start_when_a_present_claude_does_not_answer(
    failure, tmp_path, monkeypatch, capsys
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    config = tmp_path / "config"
    binary = tmp_path / "tools" / "claude" / "2.1.308" / "claude"
    binary.parent.mkdir(parents=True)
    script = "#!/bin/sh\necho not-json\n" if failure == "bad-json" else "#!/bin/sh\nsleep 5\n"
    binary.write_text(script, encoding="utf-8")
    binary.chmod(0o755)
    if failure == "timeout":
        monkeypatch.setattr(claude_auth_api, "CLAUDE_AUTH_STATUS_TIMEOUT", timedelta(seconds=0.05))
    target = main

    # Act
    exit_code = target(["auth", "--json"], environment=ENVIRONMENT, config_directory=config)

    # Assert
    printed = json.loads(capsys.readouterr().out)
    assert exit_code == 1
    assert printed["code"] == "CF999"
    assert "celestia start" in printed["message"]
    assert "runner log" not in printed["message"]


def test_should_read_the_factory_claude_tools_and_config_folder_when_auth_runs_with_no_runner(
    tmp_path, monkeypatch
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    config = tmp_path / "config"
    binary = tmp_path / "tools" / "claude" / "2.1.308" / "claude"
    binary.parent.mkdir(parents=True)
    binary.write_text("", encoding="utf-8")
    constructed: list[tuple[Path, Path]] = []

    class RecordingClaudeAuth:
        def __init__(self, tools, config_folder):
            constructed.append((tools, config_folder))
            self._auth = FakeAuth(logged_in=True)

        def status(self, pin):
            return self._auth.status(pin)

    monkeypatch.setattr(cli_app, "ClaudeAuthProcessApi", RecordingClaudeAuth)
    target = main

    # Act
    exit_code = target(["auth", "--json"], environment=ENVIRONMENT, config_directory=config)

    # Assert
    assert exit_code == 0
    assert constructed == [(HOME.claude_tools, HOME.claude_config)]


def test_should_answer_none_and_keep_the_stale_login_when_no_runner_reads_the_state(tmp_path, monkeypatch):
    # Arrange
    monkeypatch.chdir(tmp_path)
    config = tmp_path / "config"
    login_file = HOME.login_file
    login_file.parent.mkdir(parents=True)
    stale = b'{"url":"https://claude.com/cai/oauth/authorize?state=stale"}\n'
    login_file.write_bytes(stale)

    # Act
    response, _summary = cli_app._auth_without_runner(ENVIRONMENT, config, FakeAuth(logged_in=False))

    # Assert
    assert response.error_code is ErrorCode.LOGIN_REQUIRED
    assert response.data == {"state": "none"}
    assert login_file.read_bytes() == stale


@pytest.mark.parametrize("action", [[], ["--code", "123456"], ["--cancel"]], ids=["login", "code", "cancel"])
def test_should_refuse_cf601_naming_celestia_start_when_login_runs_with_no_runner(
    action, tmp_path, monkeypatch, capsys
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    config = tmp_path / "config"
    target = main

    # Act
    exit_code = target(["login", *action, "--json"], environment=ENVIRONMENT, config_directory=config)

    # Assert
    printed = json.loads(capsys.readouterr().out)
    assert exit_code == 1
    assert printed["code"] == "CF601"
    assert "celestia start" in printed["message"]
    assert "not logged in" not in printed["message"]
    assert "123456" not in printed["message"]


class _SlowRunner:
    """A runner that listens but does not answer in time."""

    def call(self, method: str, params: dict):
        raise FactoryError(
            ErrorCode.RUNNER_UNAVAILABLE,
            "The Factory runner did not answer: it did not answer within 30 s; "
            "run the command again in a minute",
        )


def test_should_not_say_the_runner_is_not_running_when_the_code_call_times_out(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(cli_app, "_runner_for", lambda environment: _SlowRunner())

    # Act
    exit_code = main(
        ["login", "--code", "example-code"],
        environment=ENVIRONMENT,
        config_directory=tmp_path / "config",
    )

    # Assert
    printed = capsys.readouterr().out
    assert exit_code == 1
    assert "did not answer within 30 s" in printed
    assert "Run `celestia auth` to see the login state." in printed
    assert "is not running" not in printed
    assert "example-code" not in printed


def test_should_print_the_url_when_the_user_starts_a_login(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    config = _login_config(tmp_path)
    auth = FakeAuth(logged_in=False)

    # Act
    with running_runner(config, auth):
        exit_code = main(["login"], environment=ENVIRONMENT, config_directory=config)

    # Assert
    assert exit_code == 0
    assert capsys.readouterr().out == (f"Sign in at {auth.url}, then run: celestia login --code <code>\n")


def test_should_verify_and_clear_the_login_when_the_user_pastes_the_code(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    config = _login_config(tmp_path)
    auth = FakeAuth(logged_in=False)
    with running_runner(config, auth):
        main(["login"], environment=ENVIRONMENT, config_directory=config)
        capsys.readouterr()
        auth.logged_in = True

        # Act
        exit_code = main(
            ["login", "--code", "example-code"], environment=ENVIRONMENT, config_directory=config
        )

    # Assert
    assert exit_code == 0
    assert capsys.readouterr().out == "Claude Code is logged in.\n"
    assert auth.child is not None
    assert auth.child.written == ["example-code"]


def test_should_clear_the_login_when_the_user_cancels(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    config = _login_config(tmp_path)
    auth = FakeAuth(logged_in=False)

    # Act
    with running_runner(config, auth):
        main(["login"], environment=ENVIRONMENT, config_directory=config)
        capsys.readouterr()
        exit_code = main(["login", "--cancel"], environment=ENVIRONMENT, config_directory=config)

    # Assert
    assert exit_code == 0
    assert capsys.readouterr().out == "The login was cancelled.\n"


def test_should_refuse_cf101_when_the_user_names_a_code_and_a_cancel(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    config = _login_config(tmp_path)

    # Act
    with running_runner(config, FakeAuth(logged_in=False)):
        exit_code = main(
            ["login", "--code", "x", "--cancel", "--json"],
            environment=ENVIRONMENT,
            config_directory=config,
        )

    # Assert
    assert exit_code == 2
    assert json.loads(capsys.readouterr().out)["code"] == "CF101"


class FakeClipboard:
    """Scripted clipboard reads for the CLI: each read returns the next value, then the empty clipboard."""

    def __init__(self, *values):
        self.values = list(values)
        self.reads = 0

    def read(self):
        self.reads += 1
        return self.values.pop(0) if self.values else ""


class _FalseyClipboard(FakeClipboard):
    """A valid clipboard that is falsey: the CLI must still use it instead of building the real one."""

    def __bool__(self):
        return False


class _ScriptedRunner:
    """A runner that answers `control.login` from a script and records every call."""

    def __init__(self, answers):
        self.answers = list(answers)
        self.calls = []

    def is_running(self):
        return True

    def call(self, method, params):
        self.calls.append((method, dict(params)))
        answer = self.answers.pop(0)
        if isinstance(answer, BaseException):
            raise answer
        return answer


class _VerifyingAuth(FakeAuth):
    """Becomes logged in when the code reaches the login child, as `claude auth status` answers."""

    def submit_code(self, attempt, code):
        super().submit_code(attempt, code)
        self.logged_in = True


class _EndedAuth(FakeAuth):
    """Its login child stops as soon as it starts, so the next status poll answers none."""

    def start_login(self, pin, timeout):
        attempt = super().start_login(pin, timeout)
        attempt.child.running = False
        return attempt


class _RefusingRunner:
    """A runner that refuses every call with CF201, as it does for a Factory Agent."""

    def __init__(self):
        self.calls = []

    def is_running(self):
        return True

    def call(self, method, params):
        self.calls.append((method, dict(params)))
        return {"status": "refused", "code": "CF201", "message": "Your Role cannot use this command"}


def _clipboard_config(tmp_path, open_browser):
    config = install_config(tmp_path / "config", "node")
    set_key(config, "open_browser", "true" if open_browser else "false")
    return config


def _clipboard_login_with_fake_clock(monkeypatch):
    """`cli_app.WaitForLoginCodeUseCase` with its real body and a scripted clock: no real sleep."""
    clock = StopClock()
    real = cli_app.WaitForLoginCodeUseCase

    def make(*arguments, **named):
        named.setdefault("sleep", clock.sleep)
        return real(*arguments, **named)

    monkeypatch.setattr(cli_app, "WaitForLoginCodeUseCase", make)


def _record_open(opens, opened=True):
    def open_url(url):
        opens.append(url)
        return opened

    return open_url


def test_should_name_the_clipboard_flag_in_the_login_help(capsys):
    # Arrange
    target = main

    # Act
    with pytest.raises(SystemExit) as exited:
        target(["login", "--help"])
    help_text = capsys.readouterr().out

    # Assert
    assert exited.value.code == 0
    assert "--clipboard" in help_text


def test_should_print_the_sign_in_url_waiting_and_logged_in_when_login_clipboard_reads_a_new_code(
    tmp_path, monkeypatch, capsys, caplog
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    caplog.set_level(logging.DEBUG)
    config = _clipboard_config(tmp_path, open_browser=False)
    auth = _VerifyingAuth(logged_in=False)
    secret = "clipboard-secret-CODE"
    baseline = "baseline-secret-BASE"
    clipboard = FakeClipboard(baseline, f"  {secret}\n")
    opens = []
    monkeypatch.setattr(cli_app, "open_url", _record_open(opens))
    _clipboard_login_with_fake_clock(monkeypatch)
    target = main

    # Act
    with running_runner(config, auth):
        exit_code = target(
            ["login", "--clipboard"], environment=ENVIRONMENT, config_directory=config, clipboard=clipboard
        )
        captured = capsys.readouterr()

    # Assert
    assert exit_code == 0
    assert captured.out == f"Sign in at {auth.url}\n{WAITING}\n{LOGGED_IN}\n"
    assert captured.err == ""
    assert secret not in captured.out + captured.err + caplog.text
    assert baseline not in captured.out + captured.err + caplog.text
    assert baseline not in "".join(opens)
    assert auth.url not in caplog.text
    assert auth.child.written == [secret]
    assert auth.statuses == 2
    assert clipboard.reads == 2
    assert opens == []
    assert not HOME.login_file.exists()


def test_should_retry_an_unreadable_baseline_and_keep_the_secret_out_of_output_and_logs(
    tmp_path, monkeypatch, capsys, caplog
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    caplog.set_level(logging.DEBUG)
    config = _clipboard_config(tmp_path, open_browser=False)
    auth = _VerifyingAuth(logged_in=False)
    secret = "clipboard-secret-CODE"
    baseline = "baseline-secret-BASE"
    clipboard = FakeClipboard(None, baseline, f"  {secret}\n")
    _clipboard_login_with_fake_clock(monkeypatch)
    target = main

    # Act
    with running_runner(config, auth):
        exit_code = target(
            ["login", "--clipboard"], environment=ENVIRONMENT, config_directory=config, clipboard=clipboard
        )
        captured = capsys.readouterr()

    # Assert
    assert exit_code == 0
    assert captured.out == f"Sign in at {auth.url}\n{WAITING}\n{LOGGED_IN}\n"
    assert captured.err == ""
    assert secret not in captured.out + captured.err + caplog.text
    assert baseline not in captured.out + captured.err + caplog.text
    assert auth.url not in caplog.text
    assert auth.child.written == [secret]
    assert clipboard.reads == 3


def test_should_print_the_sign_in_url_and_open_nothing_when_open_browser_is_false(
    tmp_path, monkeypatch, capsys, caplog
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    caplog.set_level(logging.DEBUG)
    config = _clipboard_config(tmp_path, open_browser=False)
    auth = _VerifyingAuth(logged_in=False)
    clipboard = FakeClipboard("old", "example-code")
    opens = []
    monkeypatch.setattr(cli_app, "open_url", _record_open(opens))
    _clipboard_login_with_fake_clock(monkeypatch)
    target = main

    # Act
    with running_runner(config, auth):
        exit_code = target(
            ["login", "--clipboard"], environment=ENVIRONMENT, config_directory=config, clipboard=clipboard
        )
        captured = capsys.readouterr()

    # Assert
    assert exit_code == 0
    assert opens == []
    assert captured.out == f"Sign in at {auth.url}\n{WAITING}\n{LOGGED_IN}\n"
    assert auth.url not in caplog.text


def test_should_print_the_sign_in_url_and_wait_when_open_fails(tmp_path, monkeypatch, capsys, caplog):
    # Arrange
    monkeypatch.chdir(tmp_path)
    caplog.set_level(logging.DEBUG)
    config = _clipboard_config(tmp_path, open_browser=True)
    auth = _VerifyingAuth(logged_in=False)
    clipboard = FakeClipboard("old", "example-code")
    opens = []
    monkeypatch.setattr(cli_app, "open_url", _record_open(opens, opened=False))
    _clipboard_login_with_fake_clock(monkeypatch)
    target = main

    # Act
    with running_runner(config, auth):
        exit_code = target(
            ["login", "--clipboard"], environment=ENVIRONMENT, config_directory=config, clipboard=clipboard
        )
        captured = capsys.readouterr()

    # Assert
    assert exit_code == 0
    assert opens == [auth.url]
    assert captured.out == f"Sign in at {auth.url}\n{WAITING}\n{LOGGED_IN}\n"
    assert auth.url not in caplog.text


def test_should_open_the_url_once_when_login_clipboard_runs_with_open_browser(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    config = _clipboard_config(tmp_path, open_browser=True)
    auth = _VerifyingAuth(logged_in=False)
    clipboard = FakeClipboard("old", "example-code")
    opens = []
    monkeypatch.setattr(cli_app, "open_url", _record_open(opens))
    _clipboard_login_with_fake_clock(monkeypatch)
    target = main

    # Act
    with running_runner(config, auth):
        exit_code = target(
            ["login", "--clipboard"], environment=ENVIRONMENT, config_directory=config, clipboard=clipboard
        )
        printed = capsys.readouterr().out

    # Assert
    assert exit_code == 0
    assert opens == [auth.url]
    assert printed == f"{WAITING}\n{LOGGED_IN}\n"


def test_should_refuse_with_code_rejected_and_hide_the_code_when_the_child_refuses_the_code(
    tmp_path, monkeypatch, capsys, caplog
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    caplog.set_level(logging.DEBUG)
    config = _clipboard_config(tmp_path, open_browser=False)
    auth = FakeAuth(logged_in=False)
    baseline = "baseline-secret-BASE"
    secret = "wrong-secret-code"
    clipboard = FakeClipboard(baseline, f"  {secret}\n")
    opens = []
    monkeypatch.setattr(cli_app, "open_url", _record_open(opens))
    _clipboard_login_with_fake_clock(monkeypatch)
    target = main

    # Act
    with running_runner(config, auth):
        exit_code = target(
            ["login", "--clipboard"], environment=ENVIRONMENT, config_directory=config, clipboard=clipboard
        )
        captured = capsys.readouterr()

    # Assert
    assert exit_code == 3
    assert captured.out == f"Sign in at {auth.url}\n{WAITING}\n{CODE_REJECTED}\n"
    assert captured.err == ""
    assert auth.child.written == [secret]
    assert clipboard.reads == 2
    assert opens == []
    assert secret not in captured.out + captured.err + caplog.text
    assert baseline not in captured.out + captured.err + caplog.text
    assert baseline not in "".join(opens)
    assert auth.url not in caplog.text
    assert not HOME.login_file.exists()


def test_should_print_login_ended_and_exit_three_when_login_clipboard_sees_the_login_end(
    tmp_path, monkeypatch, capsys, caplog
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    caplog.set_level(logging.DEBUG)
    config = _clipboard_config(tmp_path, open_browser=False)
    auth = _EndedAuth(logged_in=False)
    secret = "clipboard-secret-CODE"
    baseline = "baseline-secret-BASE"
    clipboard = FakeClipboard(baseline, f"{secret} with spaces")
    _clipboard_login_with_fake_clock(monkeypatch)
    target = main

    # Act
    with running_runner(config, auth):
        exit_code = target(
            ["login", "--clipboard"], environment=ENVIRONMENT, config_directory=config, clipboard=clipboard
        )
        captured = capsys.readouterr()

    # Assert
    assert exit_code == 3
    assert captured.out == f"Sign in at {auth.url}\n{WAITING}\n{NOT_A_CODE}\n{LOGIN_ENDED}\n"
    assert captured.err == ""
    assert secret not in captured.out + captured.err + caplog.text
    assert baseline not in captured.out + captured.err + caplog.text
    assert auth.url not in caplog.text
    assert clipboard.reads == 5
    assert auth.child.stops == 1
    assert not HOME.login_file.exists()


def test_should_print_only_the_response_object_when_login_clipboard_runs_with_json(
    tmp_path, monkeypatch, capsys, caplog
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    caplog.set_level(logging.DEBUG)
    config = _clipboard_config(tmp_path, open_browser=False)
    auth = _VerifyingAuth(logged_in=False)
    baseline = "baseline-secret-BASE"
    clipboard = FakeClipboard(baseline, "example-code")
    _clipboard_login_with_fake_clock(monkeypatch)
    target = main

    # Act
    with running_runner(config, auth):
        exit_code = target(
            ["login", "--clipboard", "--json"],
            environment=ENVIRONMENT,
            config_directory=config,
            clipboard=clipboard,
        )
        captured = capsys.readouterr()

    # Assert
    assert exit_code == 0
    assert captured.out.count("\n") == 1
    printed = json.loads(captured.out)
    assert printed["code"] == "CF000"
    assert printed["message"] == LOGGED_IN
    assert printed["data"] == {"state": "verified"}
    assert WAITING not in captured.out
    assert "Sign in at" not in captured.out
    assert auth.url not in captured.out
    assert auth.url not in caplog.text
    assert baseline not in captured.out + captured.err + caplog.text
    assert "example-code" not in captured.out + captured.err


def test_should_open_the_url_once_and_print_it_when_plain_login_runs_with_open_browser(
    tmp_path, monkeypatch, capsys
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    config = _clipboard_config(tmp_path, open_browser=True)
    auth = FakeAuth(logged_in=False)
    opens = []
    monkeypatch.setattr(cli_app, "open_url", _record_open(opens))
    target = main

    # Act
    with running_runner(config, auth):
        exit_code = target(["login"], environment=ENVIRONMENT, config_directory=config)
        captured = capsys.readouterr()

    # Assert
    assert exit_code == 0
    assert opens == [auth.url]
    assert captured.out == f"Sign in at {auth.url}, then run: celestia login --code <code>\n"


def test_should_exit_zero_and_read_no_clipboard_when_login_clipboard_runs_already_logged_in(
    tmp_path, monkeypatch, capsys
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    config = _clipboard_config(tmp_path, open_browser=True)
    auth = FakeAuth(logged_in=True)
    clipboard = FakeClipboard("clipboard-secret-CODE")
    opens = []
    monkeypatch.setattr(cli_app, "open_url", _record_open(opens))
    target = main

    # Act
    with running_runner(config, auth):
        exit_code = target(
            ["login", "--clipboard"], environment=ENVIRONMENT, config_directory=config, clipboard=clipboard
        )

    # Assert
    assert exit_code == 0
    assert capsys.readouterr().out == f"{LOGGED_IN}\n"
    assert clipboard.reads == 0
    assert opens == []
    assert auth.child is None
    assert auth.starts == 0


@pytest.mark.parametrize("extra", [["--code", "example-code"], ["--cancel"]], ids=["code", "cancel"])
def test_should_refuse_cf101_before_any_clipboard_read_when_clipboard_is_combined_with_code_or_cancel(
    extra, tmp_path, monkeypatch, capsys
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    clipboard = FakeClipboard("example-code")
    runner_calls = []

    def runner_for(environment):
        runner_calls.append(environment)
        raise AssertionError("no runner call on a conflict")

    monkeypatch.setattr(cli_app, "_runner_for", runner_for)
    target = main

    # Act
    exit_code = target(
        ["login", "--clipboard", *extra, "--json"],
        environment=ENVIRONMENT,
        config_directory=tmp_path / "config",
        clipboard=clipboard,
    )

    # Assert
    printed = json.loads(capsys.readouterr().out)
    assert exit_code == 2
    assert printed["code"] == "CF101"
    assert "example-code" not in printed["message"]
    assert clipboard.reads == 0
    assert runner_calls == []


def test_should_exit_three_with_role_refusal_and_read_no_clipboard_when_a_factory_agent_calls_login(
    tmp_path, monkeypatch, capsys
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    mock_runner = _RefusingRunner()
    monkeypatch.setattr(cli_app, "_runner_for", lambda environment: mock_runner)
    clipboard = FakeClipboard("clipboard-secret-CODE")
    opens = []
    monkeypatch.setattr(cli_app, "open_url", _record_open(opens))
    target = main

    # Act
    exit_code = target(
        ["login", "--clipboard"],
        environment=ENVIRONMENT,
        config_directory=tmp_path / "config",
        clipboard=clipboard,
    )
    captured = capsys.readouterr()

    # Assert
    assert exit_code == 3
    assert captured.out == "Your Role cannot use this command\n"
    assert captured.err == ""
    assert "clipboard-secret-CODE" not in captured.out + captured.err
    assert clipboard.reads == 0
    assert opens == []
    assert mock_runner.calls == [("control.login", {"action": "start"})]


def test_should_exit_one_with_cf601_and_read_no_clipboard_when_login_clipboard_runs_with_no_runner(
    tmp_path, monkeypatch, capsys
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    config = _clipboard_config(tmp_path, open_browser=False)
    clipboard = FakeClipboard("clipboard-secret-CODE")
    target = main

    # Act
    exit_code = target(
        ["login", "--clipboard"], environment=ENVIRONMENT, config_directory=config, clipboard=clipboard
    )
    captured = capsys.readouterr()

    # Assert
    assert exit_code == 1
    assert (
        captured.out
        == "The Factory runner is not running; run `celestia start`, then run `celestia login` again.\n"
    )
    assert "clipboard-secret-CODE" not in captured.out + captured.err
    assert clipboard.reads == 0


def test_should_exit_one_with_cf601_auth_guidance_and_read_no_clipboard_when_the_clipboard_runner_is_slow(
    tmp_path, monkeypatch, capsys
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    config = _clipboard_config(tmp_path, open_browser=False)
    clipboard = FakeClipboard("clipboard-secret-CODE")
    monkeypatch.setattr(cli_app, "_runner_for", lambda environment: _SlowRunner())
    target = main

    # Act
    exit_code = target(
        ["login", "--clipboard"], environment=ENVIRONMENT, config_directory=config, clipboard=clipboard
    )
    captured = capsys.readouterr()

    # Assert
    assert exit_code == 1
    assert captured.out == (
        "The Factory runner did not answer: it did not answer within 30 s; run the command again in a "
        "minute. Run `celestia auth` to see the login state.\n"
    )
    assert "is not running" not in captured.out
    assert "clipboard-secret-CODE" not in captured.out + captured.err
    assert clipboard.reads == 0


@pytest.mark.parametrize(
    ("error", "guidance"),
    [
        (
            FactoryError(ErrorCode.RUNNER_UNAVAILABLE, RUNNER_NOT_RUNNING),
            "The Factory runner is not running; run `celestia start`, then run `celestia login` again.",
        ),
        (
            FactoryError(
                ErrorCode.RUNNER_UNAVAILABLE,
                "The Factory runner did not answer: it did not answer within 30 s; run the command again in a minute",
            ),
            (
                "The Factory runner did not answer: it did not answer within 30 s; run the command again in a "
                "minute. Run `celestia auth` to see the login state."
            ),
        ),
    ],
    ids=["runner-stopped", "runner-slow"],
)
def test_should_exit_one_and_stop_the_wait_when_the_runner_is_lost_on_the_fifth_tick(
    error, guidance, tmp_path, monkeypatch, capsys, caplog
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    caplog.set_level(logging.DEBUG)
    config = _clipboard_config(tmp_path, open_browser=False)
    secret = "clipboard-secret-CODE"
    url = "https://claude.com/cai/oauth/authorize?state=example"
    mock_runner = _ScriptedRunner(
        [
            {"status": "ok", "code": "CF000", "message": "Done", "data": {"state": "pending", "url": url}},
            error,
        ]
    )
    clipboard = FakeClipboard(secret, "", "", "", "", "late-code")
    monkeypatch.setattr(cli_app, "_runner_for", lambda environment: mock_runner)
    _clipboard_login_with_fake_clock(monkeypatch)
    target = main

    # Act
    exit_code = target(
        ["login", "--clipboard"], environment=ENVIRONMENT, config_directory=config, clipboard=clipboard
    )
    captured = capsys.readouterr()

    # Assert
    assert exit_code == 1
    assert captured.out == f"Sign in at {url}\n{WAITING}\n{guidance}\n"
    assert captured.err == ""
    assert secret not in captured.out + captured.err + caplog.text
    assert url not in captured.err + caplog.text
    assert url not in guidance
    assert clipboard.reads == 5
    assert clipboard.values == ["late-code"]
    assert mock_runner.calls == [
        ("control.login", {"action": "start"}),
        ("control.login", {"action": "status"}),
    ]
    assert mock_runner.answers == []


def test_should_not_leak_the_url_or_secret_in_json_when_the_runner_is_lost_on_the_fifth_tick(
    tmp_path, monkeypatch, capsys, caplog
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    caplog.set_level(logging.DEBUG)
    config = _clipboard_config(tmp_path, open_browser=False)
    secret = "clipboard-secret-CODE"
    url = "https://claude.com/cai/oauth/authorize?state=example"
    guidance = "The Factory runner is not running; run `celestia start`, then run `celestia login` again."
    mock_runner = _ScriptedRunner(
        [
            {"status": "ok", "code": "CF000", "message": "Done", "data": {"state": "pending", "url": url}},
            FactoryError(ErrorCode.RUNNER_UNAVAILABLE, RUNNER_NOT_RUNNING),
        ]
    )
    clipboard = FakeClipboard(secret, "", "", "", "", "late-code")
    monkeypatch.setattr(cli_app, "_runner_for", lambda environment: mock_runner)
    _clipboard_login_with_fake_clock(monkeypatch)
    target = main

    # Act
    exit_code = target(
        ["login", "--clipboard", "--json"],
        environment=ENVIRONMENT,
        config_directory=config,
        clipboard=clipboard,
    )
    captured = capsys.readouterr()

    # Assert
    assert exit_code == 1
    assert captured.out.count("\n") == 1
    assert captured.out.strip() == json.dumps({"status": "failed", "code": "CF601", "message": guidance})
    assert captured.err == ""
    assert secret not in captured.out + captured.err + caplog.text
    assert url not in captured.out + captured.err + caplog.text
    assert clipboard.reads == 5
    assert clipboard.values == ["late-code"]
    assert mock_runner.calls == [
        ("control.login", {"action": "start"}),
        ("control.login", {"action": "status"}),
    ]
    assert mock_runner.answers == []


def test_should_leave_plain_code_and_cancel_login_untouched_and_read_no_clipboard_when_clipboard_is_not_used(
    tmp_path, monkeypatch, capsys
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    config = _clipboard_config(tmp_path, open_browser=False)
    auth = FakeAuth(logged_in=False)
    clipboard = FakeClipboard("clipboard-secret-CODE")
    built = []

    def build_clipboard():
        built.append(True)
        raise AssertionError("the clipboard must not be built")

    monkeypatch.setattr(cli_app, "MacosClipboardApi", build_clipboard)
    target = main

    # Act
    with running_runner(config, auth):
        plain_exit = target(["login"], environment=ENVIRONMENT, config_directory=config, clipboard=clipboard)
        plain_out = capsys.readouterr().out
        auth.logged_in = True
        code_exit = target(
            ["login", "--code", "example-code"],
            environment=ENVIRONMENT,
            config_directory=config,
            clipboard=clipboard,
        )
        code_out = capsys.readouterr().out
        cancel_exit = target(
            ["login", "--cancel"], environment=ENVIRONMENT, config_directory=config, clipboard=clipboard
        )
        cancel_out = capsys.readouterr().out

    # Assert
    assert plain_exit == 0
    assert plain_out == f"Sign in at {auth.url}, then run: celestia login --code <code>\n"
    assert code_exit == 0
    assert code_out == f"{LOGGED_IN}\n"
    assert cancel_exit == 0
    assert cancel_out == "No login waits; there is nothing to cancel.\n"
    assert auth.child.written == ["example-code"]
    assert clipboard.reads == 0
    assert built == []
    assert "clipboard-secret-CODE" not in plain_out + code_out + cancel_out
    assert not HOME.login_file.exists()


def test_should_read_the_clipboard_through_the_default_macos_api_when_no_clipboard_is_passed(
    tmp_path, monkeypatch, capsys
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    config = _clipboard_config(tmp_path, open_browser=False)
    auth = _VerifyingAuth(logged_in=False)
    clipboard = FakeClipboard("old", "example-code")
    built = []

    def build_clipboard():
        built.append(True)
        return clipboard

    monkeypatch.setattr(cli_app, "MacosClipboardApi", build_clipboard)
    _clipboard_login_with_fake_clock(monkeypatch)
    target = main

    # Act
    with running_runner(config, auth):
        exit_code = target(["login", "--clipboard"], environment=ENVIRONMENT, config_directory=config)
        captured = capsys.readouterr()

    # Assert
    assert exit_code == 0
    assert built == [True]
    assert clipboard.reads == 2
    assert auth.child.written == ["example-code"]
    assert captured.out == f"Sign in at {auth.url}\n{WAITING}\n{LOGGED_IN}\n"


def test_should_use_a_falsey_injected_clipboard_when_one_is_passed(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    config = _clipboard_config(tmp_path, open_browser=False)
    auth = _VerifyingAuth(logged_in=False)
    clipboard = _FalseyClipboard("old", "example-code")

    def build_clipboard():
        raise AssertionError("the real clipboard must not be built for an injected one")

    monkeypatch.setattr(cli_app, "MacosClipboardApi", build_clipboard)
    _clipboard_login_with_fake_clock(monkeypatch)
    target = main

    # Act
    with running_runner(config, auth):
        exit_code = target(
            ["login", "--clipboard"], environment=ENVIRONMENT, config_directory=config, clipboard=clipboard
        )
        captured = capsys.readouterr()

    # Assert
    assert bool(clipboard) is False
    assert exit_code == 0
    assert clipboard.reads == 2
    assert captured.out == f"Sign in at {auth.url}\n{WAITING}\n{LOGGED_IN}\n"


def test_should_print_only_one_json_object_with_no_progress_when_a_code_rejection_uses_json(
    tmp_path, monkeypatch, capsys, caplog
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    caplog.set_level(logging.DEBUG)
    config = _clipboard_config(tmp_path, open_browser=False)
    auth = FakeAuth(logged_in=False)
    baseline = "baseline-secret-BASE"
    secret = "wrong-secret-code"
    clipboard = FakeClipboard(baseline, f"  {secret}\n")
    _clipboard_login_with_fake_clock(monkeypatch)
    target = main

    # Act
    with running_runner(config, auth):
        exit_code = target(
            ["login", "--clipboard", "--json"],
            environment=ENVIRONMENT,
            config_directory=config,
            clipboard=clipboard,
        )
        captured = capsys.readouterr()

    # Assert
    assert exit_code == 3
    assert captured.out.count("\n") == 1
    assert captured.out.strip() == json.dumps(
        {"status": "refused", "code": "CF612", "message": CODE_REJECTED}
    )
    assert WAITING not in captured.out
    assert "Sign in at" not in captured.out
    assert auth.url not in captured.out
    assert auth.url not in caplog.text
    assert secret not in captured.out + captured.err + caplog.text
    assert baseline not in captured.out + captured.err + caplog.text
    assert captured.err == ""
    assert auth.child.written == [secret]


def test_should_print_only_one_json_object_with_no_progress_when_the_login_ends_with_json(
    tmp_path, monkeypatch, capsys, caplog
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    caplog.set_level(logging.DEBUG)
    config = _clipboard_config(tmp_path, open_browser=False)
    auth = _EndedAuth(logged_in=False)
    baseline = "baseline-secret-BASE"
    clipboard = FakeClipboard(baseline)
    _clipboard_login_with_fake_clock(monkeypatch)
    target = main

    # Act
    with running_runner(config, auth):
        exit_code = target(
            ["login", "--clipboard", "--json"],
            environment=ENVIRONMENT,
            config_directory=config,
            clipboard=clipboard,
        )
        captured = capsys.readouterr()

    # Assert
    assert exit_code == 3
    assert captured.out.count("\n") == 1
    assert captured.out.strip() == json.dumps({"status": "refused", "code": "CF612", "message": LOGIN_ENDED})
    assert WAITING not in captured.out
    assert "Sign in at" not in captured.out
    assert auth.url not in captured.out
    assert auth.url not in caplog.text
    assert baseline not in captured.out + captured.err + caplog.text
    assert captured.err == ""


def test_should_print_not_a_code_and_keep_the_secret_out_of_output_and_logs(
    tmp_path, monkeypatch, capsys, caplog
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    caplog.set_level(logging.DEBUG)
    config = _clipboard_config(tmp_path, open_browser=False)
    auth = _VerifyingAuth(logged_in=False)
    secret = "clipboard-secret-CODE"
    baseline = "baseline-secret-BASE"
    clipboard = FakeClipboard(baseline, f"{secret} with spaces", "example-code")
    _clipboard_login_with_fake_clock(monkeypatch)
    target = main

    # Act
    with running_runner(config, auth):
        exit_code = target(
            ["login", "--clipboard"], environment=ENVIRONMENT, config_directory=config, clipboard=clipboard
        )
        captured = capsys.readouterr()

    # Assert
    assert exit_code == 0
    assert captured.out == f"Sign in at {auth.url}\n{WAITING}\n{NOT_A_CODE}\n{LOGGED_IN}\n"
    assert secret not in captured.out + captured.err + caplog.text
    assert baseline not in captured.out + captured.err + caplog.text
    assert auth.url not in caplog.text
    assert auth.child.written == ["example-code"]


def test_should_exit_one_and_keep_the_secret_out_of_output_and_logs_when_the_code_call_errors(
    tmp_path, monkeypatch, capsys, caplog
):
    # Arrange
    monkeypatch.chdir(tmp_path)
    caplog.set_level(logging.DEBUG)
    config = _clipboard_config(tmp_path, open_browser=False)
    secret = "clipboard-secret-CODE"
    baseline = "baseline-secret-BASE"
    url = "https://claude.com/cai/oauth/authorize?state=example"
    mock_runner = _ScriptedRunner(
        [
            {"status": "ok", "code": "CF000", "message": "Done", "data": {"state": "pending", "url": url}},
            {
                "status": "failed",
                "code": "CF999",
                "message": "Claude Code did not answer",
            },
        ]
    )
    clipboard = FakeClipboard(baseline, secret)
    monkeypatch.setattr(cli_app, "_runner_for", lambda environment: mock_runner)
    _clipboard_login_with_fake_clock(monkeypatch)
    target = main

    # Act
    exit_code = target(
        ["login", "--clipboard"], environment=ENVIRONMENT, config_directory=config, clipboard=clipboard
    )
    captured = capsys.readouterr()

    # Assert
    assert exit_code == 1
    assert captured.out == f"Sign in at {url}\n{WAITING}\nClaude Code did not answer\n"
    assert captured.err == ""
    assert secret not in captured.out + captured.err + caplog.text
    assert baseline not in captured.out + captured.err + caplog.text
    assert url not in caplog.text
    assert mock_runner.calls == [
        ("control.login", {"action": "start"}),
        ("control.login", {"action": "code", "code": secret}),
    ]
