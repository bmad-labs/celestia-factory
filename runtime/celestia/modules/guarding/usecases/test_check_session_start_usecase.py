from pathlib import Path

from celestia.modules.guarding.models.requests.check_session_start_request import (
    CheckSessionStartRequest,
)
from celestia.modules.guarding.models.responses.hook_decision_response import HookDecisionResponse
from celestia.modules.guarding.usecases.check_session_start_usecase import CheckSessionStartUseCase
from celestia.modules.guarding.usecases.fakes import RUNNER_DOWN, FakeRegistry, FakeRunner
from celestia.modules.sessions.models.requests.register_session_start_request import (
    RegisterSessionStartRequest,
)
from celestia.modules.sessions.usecases.fakes import FakeCompactionStates
from celestia.modules.sessions.usecases.fakes import FakeRecords as RecordingRecords
from celestia.modules.sessions.usecases.fakes import FakeRegistry as RecordingRegistry
from celestia.modules.sessions.usecases.register_session_start_usecase import (
    RegisterSessionStartUseCase,
)
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.utils.error_codes import ErrorCode

SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
INPUT = {"session_id": SESSION, "cwd": "/Users/u/.celestia/acme-shop/work/po", "source": "startup"}
HOME = FactoryHome(Path("/h"))
WATCHING = {
    "hookSpecificOutput": {
        "hookEventName": "SessionStart",
        "watchPaths": ["/h/registry/doorbell/po.bell"],
    }
}
STOPPED = {
    "continue": False,
    "stopReason": f"CF207 {ErrorCode.SESSION_NOT_FACTORY.message}",
}


def _use_case(marker="n-1", runner=None, sessions=None):
    registered = [make_session("po", Role.PO, SESSION, 1001, marker=marker)] if sessions is None else sessions
    return CheckSessionStartUseCase(FakeRegistry(registered), runner or FakeRunner(), HOME)


def _request(environment=None, pid=900):
    return CheckSessionStartRequest.from_hook_input(INPUT, environment or {}, pid)


def test_should_report_the_socket_and_watch_the_bell_when_the_marker_matches():
    # Arrange
    runner = FakeRunner()
    target = _use_case("n-1", runner)
    environment = {
        "FACTORY_SETTINGS_MARKER": "n-1",
        "CLAUDE_CODE_MESSAGING_SOCKET": "/private/tmp/claude-501/msg-48211.sock",
    }

    # Act
    decision = target.execute(_request(environment))

    # Assert
    assert decision == HookDecisionResponse(0, WATCHING)
    [(method, params)] = runner.calls
    assert method == "hook.session-start"
    assert params == {
        "session_id": SESSION,
        "pid": 900,
        "source": "startup",
        "marker": "n-1",
        "cwd": "/Users/u/.celestia/acme-shop/work/po",
        "messaging_socket": "/private/tmp/claude-501/msg-48211.sock",
    }


def test_should_end_the_session_and_report_nothing_when_the_registry_holds_another_marker():
    # Arrange
    runner = FakeRunner()
    target = _use_case("n-2", runner)

    # Act
    decision = target.execute(_request({"FACTORY_SETTINGS_MARKER": "n-1"}))

    # Assert
    assert (decision.exit_code, decision.stdout) == (0, STOPPED)
    assert runner.calls == []


def test_should_end_the_session_when_the_environment_holds_no_marker():
    # Arrange
    target = _use_case("n-1")

    # Act
    decision = target.execute(_request({}))

    # Assert
    assert decision.stdout == STOPPED


def test_should_keep_the_local_answer_when_the_runner_is_down():
    # Arrange
    target = _use_case("n-1", FakeRunner(error=RUNNER_DOWN))
    environment = {"FACTORY_SETTINGS_MARKER": "n-1", "FACTORY_AGENT_ID": "po"}

    # Act
    decision = target.execute(_request(environment))

    # Assert
    assert decision.stdout == WATCHING


def test_should_end_the_session_when_the_runner_refuses_the_report():
    # Arrange
    refused = FakeRunner({"status": "refused", "code": "CF207", "message": "not this session"})
    target = _use_case("n-1", refused)

    # Act
    decision = target.execute(_request({"FACTORY_SETTINGS_MARKER": "n-1"}))

    # Assert
    assert decision.stdout == STOPPED


def test_should_keep_the_local_answer_when_the_report_fails_for_another_reason():
    # Arrange
    failed = FakeRunner({"status": "failed", "code": "CF301", "message": "the registry is locked"})
    target = _use_case("n-1", failed)

    # Act
    decision = target.execute(_request({"FACTORY_SETTINGS_MARKER": "n-1"}))

    # Assert
    assert decision.stdout == WATCHING


def test_should_accept_the_report_it_sends_when_the_runner_consumer_reads_it():
    # Arrange
    runner = FakeRunner()
    producer = _use_case("n-1", runner)
    environment = {
        "FACTORY_SETTINGS_MARKER": "n-1",
        "CLAUDE_CODE_MESSAGING_SOCKET": "/tmp/msg-48211.sock",
    }
    producer.execute(_request(environment))
    [(method, params)] = runner.calls
    registry = RecordingRegistry([make_session("po", Role.PO, SESSION, 1001, marker="n-1")])
    consumer = RegisterSessionStartUseCase(registry, RecordingRecords(), FakeCompactionStates())

    # Act
    presenter = consumer.execute(
        RegisterSessionStartRequest.from_params(params, Caller("po", Role.PO, SESSION))
    )

    # Assert
    assert method == "hook.session-start"
    assert presenter.to_data() == {"decision": "allow"}
    [saved] = registry.saved
    assert saved.messaging_socket == "/tmp/msg-48211.sock"


def test_should_answer_nothing_when_the_registry_has_no_entry_and_no_agent_id_names_a_bell():
    # Arrange
    target = _use_case("n-1", sessions=[])

    # Act
    decision = target.execute(_request({"FACTORY_SETTINGS_MARKER": "n-1"}))

    # Assert
    assert (decision.exit_code, decision.stdout) == (0, None)


def test_should_watch_the_bell_of_the_registry_entry_when_the_env_names_no_agent():
    # Arrange
    target = _use_case("n-1")

    # Act
    decision = target.execute(_request({"FACTORY_SETTINGS_MARKER": "n-1"}))

    # Assert
    assert decision.stdout == WATCHING


def test_should_watch_the_registry_agents_bell_when_the_env_names_another_agent():
    # Arrange
    target = _use_case("n-1")
    environment = {"FACTORY_SETTINGS_MARKER": "n-1", "FACTORY_AGENT_ID": "review-lead"}

    # Act
    decision = target.execute(_request(environment))

    # Assert
    assert decision.stdout == WATCHING


def test_should_carry_the_messaging_token_with_the_socket_when_the_session_has_one():
    # Arrange
    runner = FakeRunner()
    target = _use_case("n-1", runner)
    environment = {
        "FACTORY_SETTINGS_MARKER": "n-1",
        "CLAUDE_CODE_MESSAGING_SOCKET": "/private/tmp/claude-501/msg-48211.sock",
        "CLAUDE_CODE_MESSAGING_TOKEN": "tok-1",
    }

    # Act
    target.execute(_request(environment))

    # Assert
    [(_, params)] = runner.calls
    assert params["messaging_token"] == "tok-1"
