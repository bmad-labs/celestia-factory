from celestia.modules.guarding.usecases.fakes import RUNNER_DOWN, FakeRunner
from celestia.modules.guarding.usecases.report_message_sent_usecase import ReportMessageSentUseCase

SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
SEND = {
    "session_id": SESSION,
    "hook_event_name": "PostToolUse",
    "tool_name": "SendMessage",
    "tool_input": {"to": "Neuvillette", "message": "PR 42 is ready"},
}
REFUSED = {"status": "refused", "code": "CF207", "message": "not a Factory session"}


def _target(runner=None):
    return ReportMessageSentUseCase(runner or FakeRunner())


def test_should_report_the_session_receiver_and_text_when_a_send_was_delivered():
    # Arrange
    runner = FakeRunner()
    target = _target(runner)

    # Act
    result = target.execute(SEND)

    # Assert
    assert runner.calls == [
        ("hook.message-sent", {"session_id": SESSION, "to": "Neuvillette", "text": "PR 42 is ready"})
    ]
    assert (result.exit_code, result.stdout, result.stderr) == (0, None, None)


def test_should_report_nothing_when_another_tool_finished():
    # Arrange
    runner = FakeRunner()
    target = _target(runner)

    # Act
    result = target.execute({"session_id": SESSION, "tool_name": "Read", "tool_input": {}})

    # Assert
    assert runner.calls == []
    assert (result.exit_code, result.stdout) == (0, None)


def test_should_report_nothing_when_the_send_names_no_receiver():
    # Arrange
    runner = FakeRunner()
    target = _target(runner)

    # Act
    result = target.execute(SEND | {"tool_input": {"message": "hello"}})

    # Assert
    assert runner.calls == []
    assert (result.exit_code, result.stdout) == (0, None)


def test_should_allow_when_the_runner_is_down():
    # Arrange
    target = _target(FakeRunner(error=RUNNER_DOWN))

    # Act
    result = target.execute(SEND)

    # Assert
    assert (result.exit_code, result.stdout) == (0, None)


def test_should_allow_when_the_runner_refuses_the_report():
    # Arrange
    target = _target(FakeRunner(answer=REFUSED))

    # Act
    result = target.execute(SEND)

    # Assert
    assert (result.exit_code, result.stdout) == (0, None)
