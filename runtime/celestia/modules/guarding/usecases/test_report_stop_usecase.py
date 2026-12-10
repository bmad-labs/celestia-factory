import pytest

from celestia.modules.guarding.models.requests.report_stop_request import ReportStopRequest
from celestia.modules.guarding.usecases.report_stop_usecase import ReportStopUseCase
from celestia.shared.domain.rules.user_question import asks_the_user
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

ALLOWED = {"status": "ok", "code": "CF000", "message": "Done", "data": {}}
BLOCKED = {
    "status": "ok",
    "code": "CF000",
    "message": "Done",
    "data": {"decision": "block", "reason": "This turn recorded no outcome."},
}
TURN_CHECK = {
    "session_id": "s",
    "stop_hook_active": False,
    "last_assistant_message": "",
    "background_tasks": 0,
}


class FakeRunner:
    """Records each call; `answers` answers by method, and `answer` covers the rest."""

    def __init__(self, answer=None, error: FactoryError | None = None, answers=None):
        self.calls = []
        self.answer = answer if answer is not None else ALLOWED
        self.answers = dict(answers or {})
        self.error = error

    def call(self, method, params):
        self.calls.append((method, params))
        if self.error is not None:
            raise self.error
        return self.answers.get(method, self.answer)


def _request(role: str = "dev", **input_changes) -> ReportStopRequest:
    return ReportStopRequest.from_hook_input({"session_id": "s", **input_changes}, {"FACTORY_ROLE": role})


def test_should_answer_block_with_the_runner_reason_when_the_turn_check_blocks():
    # Arrange
    runner = FakeRunner(answers={"hook.turn-check": BLOCKED})
    target = ReportStopUseCase(runner)

    # Act
    result = target.execute(_request())

    # Assert
    assert runner.calls == [("hook.turn-check", TURN_CHECK)]
    assert (result.exit_code, result.stdout) == (
        0,
        {"decision": "block", "reason": "This turn recorded no outcome."},
    )


def test_should_allow_when_the_runner_is_down():
    # Arrange
    runner = FakeRunner(error=FactoryError(ErrorCode.RUNNER_UNAVAILABLE))
    target = ReportStopUseCase(runner)

    # Act
    result = target.execute(_request())

    # Assert
    assert (result.exit_code, result.stdout) == (0, None)


def test_should_allow_when_the_turn_check_is_refused():
    # Arrange
    runner = FakeRunner(answer={"status": "refused", "code": "CF207", "message": "no"})
    target = ReportStopUseCase(runner)

    # Act
    result = target.execute(_request())

    # Assert
    assert result.stdout is None


def test_should_skip_the_dev_read_when_the_turn_is_blocked():
    # Arrange
    runner = FakeRunner(answers={"hook.turn-check": BLOCKED})
    target = ReportStopUseCase(runner)

    # Act
    target.execute(_request())

    # Assert
    assert [method for method, _ in runner.calls] == ["hook.turn-check"]


def test_should_read_the_dev_result_when_the_turn_is_allowed():
    # Arrange
    runner = FakeRunner()
    target = ReportStopUseCase(runner)

    # Act
    result = target.execute(_request())

    # Assert
    assert runner.calls == [("hook.turn-check", TURN_CHECK), ("hook.stop", {"session_id": "s"})]
    assert (result.exit_code, result.stdout) == (0, None)


def test_should_read_the_build_result_for_no_other_role_when_the_turn_is_allowed():
    # Arrange
    runner = FakeRunner()
    target = ReportStopUseCase(runner)

    # Act
    result = target.execute(_request("review-lead"))

    # Assert
    assert [method for method, _ in runner.calls] == ["hook.turn-check"]
    assert result.stdout is None


def test_should_cut_the_last_message_to_its_tail_and_count_the_background_tasks():
    # Arrange
    target = ReportStopRequest
    message = "x" * 26000 + " Should I park todo-cli.1?"

    # Act
    result = target.from_hook_input(
        {
            "session_id": "s",
            "stop_hook_active": True,
            "last_assistant_message": message,
            "background_tasks": [{"id": 1}, {"id": 2}],
        },
        {},
    )

    # Assert
    assert (len(result.last_assistant_message), result.background_tasks) == (20000, 2)
    assert result.last_assistant_message.endswith("Should I park todo-cli.1?")
    assert result.stop_hook_active is True


def test_should_allow_without_the_dev_read_when_the_turn_check_faults():
    # Arrange
    runner = FakeRunner(error=FactoryError(ErrorCode.RUNNER_UNAVAILABLE))
    target = ReportStopUseCase(runner)

    # Act
    result = target.execute(_request())

    # Assert
    assert [method for method, _ in runner.calls] == ["hook.turn-check"]
    assert (result.exit_code, result.stdout) == (0, None)


def test_should_refuse_cf101_when_the_input_has_no_session_id():
    # Arrange
    target = ReportStopRequest

    # Act
    act = lambda: target.from_hook_input({}, {"FACTORY_ROLE": "dev"})

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID


def test_should_keep_the_question_when_the_tail_cut_splits_a_fence():
    # Arrange
    message = "x" * 1000 + "\n```\n" + "y" * 25000 + "\n```\n\nShould I park todo-cli.1?"
    target = ReportStopRequest

    # Act
    request = target.from_hook_input({"session_id": "s", "last_assistant_message": message}, {})

    # Assert
    sent = request.turn_check_params()["last_assistant_message"]
    assert len(sent) <= 20000
    assert asks_the_user(sent) is True
