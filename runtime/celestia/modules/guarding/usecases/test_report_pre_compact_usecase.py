import pytest

from celestia.modules.guarding.usecases.report_pre_compact_usecase import ReportPreCompactUseCase
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

OK = {"status": "ok", "code": "CF000", "message": "Done", "data": {"compactions": 1}}
REFUSED = {"status": "refused", "code": "CF207", "message": "not a Factory session"}


class FakeRunner:
    """Records each call; `answer` is what the socket returns, `error` what it raises."""

    def __init__(self, answer=None, error: FactoryError | None = None):
        self.calls = []
        self.answer = answer if answer is not None else OK
        self.error = error

    def call(self, method, params):
        self.calls.append((method, params))
        if self.error is not None:
            raise self.error
        return self.answer


@pytest.mark.parametrize("trigger", ["manual", "auto"])
def test_should_report_the_trigger_and_allow_when_the_compaction_arrives(trigger):
    # Arrange
    runner = FakeRunner()
    target = ReportPreCompactUseCase(runner)

    # Act
    result = target.execute({"session_id": "s", "trigger": trigger})

    # Assert
    assert runner.calls == [("hook.pre-compact", {"session_id": "s", "trigger": trigger})]
    assert (result.exit_code, result.stdout) == (0, None)


def test_should_count_an_unknown_trigger_as_unplanned_when_claude_code_sends_one():
    # Arrange
    runner = FakeRunner()
    target = ReportPreCompactUseCase(runner)

    # Act
    target.execute({"session_id": "s", "trigger": "something new"})

    # Assert
    assert runner.calls == [("hook.pre-compact", {"session_id": "s", "trigger": "auto"})]


def test_should_allow_when_the_runner_is_down():
    # Arrange
    runner = FakeRunner(error=FactoryError(ErrorCode.RUNNER_UNAVAILABLE))
    target = ReportPreCompactUseCase(runner)

    # Act
    result = target.execute({"session_id": "s", "trigger": "auto"})

    # Assert
    assert (result.exit_code, result.stdout) == (0, None)


def test_should_allow_when_the_runner_refuses_the_report():
    # Arrange
    runner = FakeRunner(answer=REFUSED)
    target = ReportPreCompactUseCase(runner)

    # Act
    result = target.execute({"session_id": "s", "trigger": "auto"})

    # Assert
    assert (result.exit_code, result.stdout) == (0, None)
