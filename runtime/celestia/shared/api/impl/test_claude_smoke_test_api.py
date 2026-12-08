import json
import shutil
import tempfile
from pathlib import Path

import pytest

from celestia.shared.api.impl.claude_smoke_test_api import ClaudeSmokeTestApi
from celestia.shared.domain.rules.claude_provider import ClaudeProvider
from celestia.shared.domain.rules.transcript_path import transcript_path
from celestia.shared.domain.types.agent_status import AgentStatus
from celestia.shared.domain.types.smoke_check import CHECKS
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PIN = "2.1.308"


@pytest.fixture(autouse=True)
def clean_scratch():
    """A run whose check fails keeps its scratch folder for the User; a test run must not."""
    before = set(Path(tempfile.gettempdir()).glob("celestia-smoke-*"))
    yield
    for folder in set(Path(tempfile.gettempdir()).glob("celestia-smoke-*")) - before:
        shutil.rmtree(folder, ignore_errors=True)


class FakeSmokeApi:
    """Plays the probes a real session would run, without starting one.

    `failing` names the proof to withhold: the hook that never fires, the file the deny let through, the
    transcript that never shows the line, or the agent status that never appears.
    """

    def __init__(self, failing: str | None = None, socket: bool = True) -> None:
        self.failing = failing
        self.socket = socket
        self.started = 0
        self.stopped = 0
        self.permission_modes: list[str] = []
        # One status per `agents` call: a real session goes busy, then idle again.
        self.queue: list[str] = []
        self.tokens: list[str | None] = []
        self._launch = None

    def print_turn(self, launch, environment):
        self._launch = launch
        if "touch denied.txt" in launch.first_prompt:
            if self.failing != "deny-hook":
                self._hook(launch, "pre-tool-use", {"session_id": "s", "tool_name": "Bash"})
            if self.failing == "deny-ran":
                (launch.cwd / "denied.txt").write_text("created\n")
            return 0
        if self.failing != "settings-hook":
            self._hook(launch, "session-start", {"session_id": "s", "source": "startup"})
        return 0

    def start(self, launch):
        self._launch = launch
        self.started += 1
        self.permission_modes.append(launch.permission_mode)
        if "waiting-skill.md" in launch.first_prompt:
            self.queue.append("waiting")
            if self.failing != "permission-request-hook":
                self._hook(launch, "permission-request", {"session_id": "s", "tool_name": "Write"})
            return
        self.queue.extend(["busy", "idle"])
        self._reading(launch, 0.01)

    def start_failing(self, launch):
        self._launch = launch
        if self.failing != "stop-failure-hook":
            self._hook(
                launch,
                "stop-failure",
                {"session_id": "s", "error": "unknown", "last_assistant_message": "API Error: 400"},
            )

    def stop(self):
        self.stopped += 1

    def agents(self, launch):
        status = self.queue.pop(0) if self.queue else "idle"
        return [AgentStatus("s", "smoke", 42, status)]

    def send_socket_line(self, socket_path, line, token):
        if self.failing == "socket-line":
            return
        self.tokens.append(token)
        self._transcript(self._launch, json.loads(line)["message"]["content"])
        self._reading(self._launch, 0.02)
        self.queue.extend(["busy", "idle"])

    def ring(self, bell, line):
        if self.failing == "bell":
            return
        self._hook(self._launch, "file-changed", {"session_id": "s"})
        self.queue.extend(["busy", "idle"])

    def transcript(self, config_folder, cwd, session_id):
        try:
            return transcript_path(config_folder, cwd, session_id).read_text(encoding="utf-8").splitlines()
        except OSError:
            return []

    def capture(self):
        return "pane"

    def window(self):
        return "w1"

    def _hook(self, launch, event, document):
        folder = _scratch(launch) / "hooks"
        folder.mkdir(parents=True, exist_ok=True)
        entry = {"event": event, "input": document, "env": {}}
        if event == "session-start" and self.socket:
            entry["env"]["CLAUDE_CODE_MESSAGING_SOCKET"] = str(_scratch(launch) / "inbox.sock")
            (_scratch(launch) / "auth.token").write_text("token-1", encoding="utf-8")
        with (folder / f"{event}.jsonl").open("a", encoding="utf-8") as log:
            log.write(json.dumps(entry) + "\n")

    def _reading(self, launch, cost):
        """One status-line reading of the session, as the status line writes it (AD-13)."""
        path = _scratch(launch) / "meter" / "status-lines.jsonl"
        path.parent.mkdir(parents=True, exist_ok=True)
        document = {"session_id": launch.session_id, "cost": {"total_cost_usd": cost}}
        with path.open("a", encoding="utf-8") as log:
            log.write(json.dumps(document) + "\n")

    def _transcript(self, launch, text):
        path = transcript_path(launch.config_folder, launch.cwd, launch.session_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        line = json.dumps({"type": "user", "message": {"role": "user", "content": text}})
        with path.open("a", encoding="utf-8") as log:
            log.write(line + "\n")


def _scratch(launch) -> Path:
    """`<scratch>/home/claude/smoke.settings.json` names the run's scratch folder."""
    return launch.settings.parents[2]


class FakeClock:
    """A clock that jumps by the sleep it is asked for, so a poll loop ends at once."""

    def __init__(self) -> None:
        self.now = 0.0

    def __call__(self) -> float:
        return self.now

    def sleep(self, seconds: float) -> None:
        self.now += seconds


def _target(tmp_path, **kwargs):
    tools = tmp_path / "tools"
    (tools / PIN).mkdir(parents=True)
    (tools / PIN / "claude").write_text("binary\n", encoding="utf-8")
    fake = FakeSmokeApi(**kwargs)
    clock = FakeClock()
    target = ClaudeSmokeTestApi(
        tools,
        fake,
        ClaudeProvider(),
        tmp_path / "user-settings.json",
        clock=clock,
        sleep=clock.sleep,
    )
    return target, fake, tools


def _written(tools: Path) -> dict:
    lines = (tools / PIN / "smoke-test.jsonl").read_text(encoding="utf-8").splitlines()
    return json.loads(lines[-1])


def test_should_log_one_line_per_run_and_mark_it_passed_when_every_check_passes(tmp_path):
    # Arrange
    target, _fake, tools = _target(tmp_path)

    # Act
    report = target.run(PIN)

    # Assert
    assert report.passed is True
    assert [result.check for result in report.results] == list(CHECKS)
    written = _written(tools)
    assert written["pin"] == PIN
    assert written["passed"] is True
    assert [check["id"] for check in written["checks"]] == [check.id for check in CHECKS]


def test_should_answer_passed_from_the_evidence_file_when_the_last_run_of_the_pin_passed(tmp_path):
    # Arrange
    target, _fake, _tools = _target(tmp_path)
    target.run(PIN)

    # Act
    result = target.passed(PIN)

    # Assert
    assert result is True


def test_should_refuse_with_cf605_when_the_factory_install_is_missing(tmp_path):
    # Arrange
    tools = tmp_path / "tools"
    tools.mkdir()
    target = ClaudeSmokeTestApi(tools, FakeSmokeApi(), ClaudeProvider(), tmp_path / "user-settings.json")

    # Act
    act = lambda: target.run(PIN)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.CLAUDE_VERSION_MISMATCH
    assert "is not the Factory's own install of 2.1.308" in raised.value.message


def test_should_answer_not_passed_when_the_pin_has_no_evidence(tmp_path):
    # Arrange
    target, _fake, _tools = _target(tmp_path)

    # Act
    result = target.passed("2.1.312")

    # Assert
    assert result is False


def test_should_stop_at_the_first_failure_and_keep_the_scratch_folder_and_its_evidence(tmp_path):
    # Arrange
    target, _fake, tools = _target(tmp_path, failing="settings-hook")

    # Act
    report = target.run(PIN)

    # Assert
    assert report.passed is False
    assert [result.check.id for result in report.results] == ["settings-hooks"]
    assert Path(report.scratch).is_dir()
    written = _written(tools)
    assert written["failed_check"] == "settings-hooks"
    assert written["passed"] is False


def test_should_remove_the_scratch_folder_when_every_check_passes(tmp_path):
    # Arrange
    target, fake, _tools = _target(tmp_path)

    # Act
    report = target.run(PIN)

    # Assert
    assert Path(report.scratch).exists() is False
    assert fake.stopped >= 1


def test_should_fail_the_socket_check_and_name_the_variable_when_no_socket_is_reported(tmp_path):
    # Arrange
    target, _fake, _tools = _target(tmp_path, socket=False)

    # Act
    report = target.run(PIN)

    # Assert
    failure = report.failure
    assert failure is not None
    assert failure.check.id == "messaging-socket"
    assert "CLAUDE_CODE_MESSAGING_SOCKET" in failure.detail


def test_should_fail_the_deny_check_when_the_denied_command_still_ran(tmp_path):
    # Arrange
    target, _fake, _tools = _target(tmp_path, failing="deny-ran")

    # Act
    report = target.run(PIN)

    # Assert
    failure = report.failure
    assert failure is not None
    assert failure.check.id == "pre-tool-use-deny"
    assert "still created its file" in failure.detail


def test_should_fail_the_stop_failure_check_when_no_input_arrives(tmp_path):
    # Arrange
    target, _fake, _tools = _target(tmp_path, failing="stop-failure-hook")

    # Act
    report = target.run(PIN)

    # Assert
    failure = report.failure
    assert failure is not None
    assert failure.check.id == "stop-failure-input"


def test_should_fail_the_bell_check_when_the_line_never_woke_the_session(tmp_path):
    # Arrange
    target, _fake, _tools = _target(tmp_path, failing="bell")

    # Act
    report = target.run(PIN)

    # Assert
    failure = report.failure
    assert failure is not None
    assert failure.check.id == "file-changed-wake"


def test_should_fail_the_waiting_check_when_no_permission_request_arrives(tmp_path):
    # Arrange
    target, _fake, _tools = _target(tmp_path, failing="permission-request-hook")

    # Act
    report = target.run(PIN)

    # Assert
    failure = report.failure
    assert failure is not None
    assert failure.check.id == "agent-statuses"


def test_should_start_the_waiting_check_in_accept_edits_when_the_run_reaches_it(tmp_path):
    # Arrange
    target, fake, _tools = _target(tmp_path)

    # Act
    target.run(PIN)

    # Assert
    assert fake.permission_modes[-1] == "acceptEdits"


def test_should_log_the_real_hook_input_and_its_field_names_when_the_checks_pass(tmp_path):
    # Arrange
    target, _fake, _tools = _target(tmp_path)

    # Act
    report = target.run(PIN)

    # Assert
    assert report.evidence["hook_inputs"]["SessionStart"] == {"session_id": "s", "source": "startup"}
    assert report.evidence["hook_fields"]["SessionStart"] == ["session_id", "source"]
    assert report.evidence["hook_fields"]["StopFailure"] == [
        "error",
        "last_assistant_message",
        "session_id",
    ]
    assert report.evidence["messaging_socket"] is True
    assert report.evidence["socket_handshake"] is True


def test_should_name_the_pre_trust_key_it_wrote_when_the_checks_pass(tmp_path):
    # Arrange
    target, _fake, _tools = _target(tmp_path)

    # Act
    report = target.run(PIN)

    # Assert
    assert report.evidence["pre_trust_key"]["key"].endswith(".hasTrustDialogAccepted")
    assert "projects[" in report.evidence["pre_trust_key"]["key"]
    assert report.evidence["pre_trust_key"]["observed"] is True


def test_should_log_every_agent_status_it_saw_when_the_checks_pass(tmp_path):
    # Arrange
    target, _fake, _tools = _target(tmp_path)

    # Act
    report = target.run(PIN)

    # Assert
    assert report.evidence["agent_statuses"] == ["busy", "idle", "waiting"]


def test_should_log_the_real_file_changed_input_when_the_bell_woke_the_session(tmp_path):
    # Arrange
    target, _fake, _tools = _target(tmp_path)

    # Act
    report = target.run(PIN)

    # Assert
    assert report.evidence["hook_inputs"]["FileChanged"] == {"session_id": "s"}
    assert report.evidence["hook_fields"]["FileChanged"] == ["session_id"]
    assert report.passed is True


def test_should_send_the_auth_line_the_session_gave_when_the_socket_check_runs(tmp_path):
    # Arrange
    target, fake, _tools = _target(tmp_path)

    # Act
    report = target.run(PIN)

    # Assert
    assert fake.tokens == ["token-1"]
    assert report.passed is True
