import asyncio
import json
import os
import plistlib
import subprocess
import sys
import threading
import time
from contextlib import ExitStack, contextmanager
from datetime import timedelta
from pathlib import Path

import pytest

from celestia.apps import cli_app
from celestia.apps.cli_app import main
from celestia.apps.runner_app import OutsideCalls, build_runner
from celestia.modules.control.usecases.fakes import FakeClaude
from celestia.modules.publishing.usecases.fakes import FakeAppToken, FakeGit
from celestia.shared.api.impl.login_shell_env_api import LoginShellEnvApi
from celestia.shared.api.impl.macos_launchd_api import MacosLaunchdApi
from celestia.shared.api.impl.run_fakes import FakeRun
from celestia.shared.api.impl.tmux_cli_api import TmuxCliApi
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.shared.files.repositories.json_registry_repository import JsonRegistryRepository

CLI_SCRIPT = Path(__file__).resolve().parent / "cli_app.py"
ALL_PRESENT = {
    "uv": "uv 0.11.21",
    "tmux": "tmux 3.6b",
    "git": "git version 2.54.0",
    "gh": "gh version 2.103.0",
    "claude": "2.1.308 (Claude Code)",
}


def test_should_print_response_object_only_when_json_is_asked(capsys):
    # Arrange
    probe = ALL_PRESENT.get
    target = main

    # Act
    exit_code = target(["install-check", "--json"], probe)

    # Assert
    printed = json.loads(capsys.readouterr().out)
    assert exit_code == 0
    assert printed["status"] == "ok"
    assert [tool["name"] for tool in printed["data"]["tools"]] == ["uv", "tmux", "git", "gh", "claude"]


def test_should_exit_three_with_cf607_when_json_is_asked_and_a_tool_is_missing(capsys):
    # Arrange
    probe = (ALL_PRESENT | {"gh": None}).get
    target = main

    # Act
    exit_code = target(["install-check", "--json"], probe)

    # Assert
    printed = json.loads(capsys.readouterr().out)
    assert exit_code == 3
    assert printed["code"] == "CF607"


def test_should_print_plain_summary_when_json_is_not_asked(capsys):
    # Arrange
    probe = (ALL_PRESENT | {"uv": "uv 0.10.9"}).get
    target = main

    # Act
    exit_code = target(["install-check"], probe)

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
    exit_code = target(["install-check", "--json"], probe)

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


class FakeProcessTree:
    def ancestors(self, pid):
        return [pid, 1]


@contextmanager
def running_runner():
    """The runner app built with fake outside calls and no config, served on its own thread."""
    runner = build_runner(
        HOME,
        GitHubRepo("acme", "shop"),
        Path("no-config"),
        OutsideCalls(
            FakeGit(),
            FakeProcessTree(),
            lambda config: FakeAppToken(),
            FakeClaude(),
            TmuxCliApi(lambda: "", FakeRun(lambda argv: (0, "", ""))),
            LoginShellEnvApi({}, FakeRun(lambda argv: (1, "", ""))),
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


def test_should_write_plist_start_runner_and_send_start_when_runner_is_down(product_checkout, capsys):
    # Arrange
    with ExitStack() as stack:
        launchd = LaunchdStartingRunner(product_checkout / "LaunchAgents", stack)
        target = main

        # Act
        exit_code = target(["start", "bp"], environment=ENVIRONMENT, launchd=launchd)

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
    assert plist["ProgramArguments"][-4:] == ["--home", str(product_checkout / "h"), "--repo", "acme/shop"]


def test_should_exit_two_with_cf101_when_status_runs_outside_a_github_checkout(tmp_path, monkeypatch, capsys):
    # Arrange
    monkeypatch.chdir(tmp_path)
    target = main

    # Act
    exit_code = target(["status", "--json"], environment={})

    # Assert
    assert exit_code == 2
    assert json.loads(capsys.readouterr().out)["code"] == "CF101"


def test_should_wait_the_start_answer_timeout_only_when_start_calls_the_runner(product_checkout, monkeypatch):
    # Arrange
    timeouts = {}

    class RecordingRunner:
        def __init__(self, socket_path, answer_timeout=None):
            self.answer_timeout = answer_timeout

        def is_running(self):
            return True

        def call(self, method, params):
            timeouts[method] = self.answer_timeout
            return {"status": "ok", "code": "CF000", "message": "Done", "data": {"summary": "ok"}}

    monkeypatch.setattr(cli_app, "RunnerRpcApi", RecordingRunner)
    target = main

    # Act
    target(["status"], environment=ENVIRONMENT)
    target(["start", "bp"], environment=ENVIRONMENT)

    # Assert
    assert timeouts == {"control.status": None, "control.start": timedelta(minutes=14, seconds=52)}
