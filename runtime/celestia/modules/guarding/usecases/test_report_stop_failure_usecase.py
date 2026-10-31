from celestia.modules.guarding.models.requests.report_stop_failure_request import (
    ReportStopFailureRequest,
)
from celestia.modules.guarding.usecases.report_stop_failure_usecase import ReportStopFailureUseCase
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

USER = {"status": "ok", "code": "CF000", "message": "Done", "data": {}}


class FakeRunner:
    """Records each call; `answer` is what the socket returns, `error` what it raises."""

    def __init__(self, answer=None, error: FactoryError | None = None):
        self.calls = []
        self.answer = answer if answer is not None else USER
        self.error = error

    def call(self, method, params):
        self.calls.append((method, params))
        if self.error is not None:
            raise self.error
        return self.answer


def test_should_report_the_failure_and_allow_when_the_hook_input_names_one():
    # Arrange
    runner = FakeRunner()
    target = ReportStopFailureUseCase(runner)

    # Act
    result = target.execute(
        ReportStopFailureRequest.from_hook_input({"session_id": "s", "error": "rate_limit"})
    )

    # Assert
    assert runner.calls == [("hook.stop-failure", {"session_id": "s", "error": "rate_limit"})]
    assert result.exit_code == 0
    assert result.stdout is None


def test_should_pass_the_reset_on_when_the_hook_input_names_one():
    # Arrange
    runner = FakeRunner()
    target = ReportStopFailureUseCase(runner)

    # Act
    target.execute(
        ReportStopFailureRequest.from_hook_input(
            {"session_id": "s", "error": "rate_limit", "resets_at": "2026-11-02T14:00:00Z"}
        )
    )

    # Assert
    assert runner.calls[0][1]["resets_at"] == "2026-11-02T14:00:00Z"


def test_should_allow_anyway_when_the_runner_does_not_answer():
    # Arrange
    runner = FakeRunner(error=FactoryError(ErrorCode.RUNNER_UNAVAILABLE))
    target = ReportStopFailureUseCase(runner)

    # Act
    result = target.execute(
        ReportStopFailureRequest.from_hook_input({"session_id": "s", "error": "rate_limit"})
    )

    # Assert
    assert result.exit_code == 0
    assert result.stdout is None


def test_should_allow_anyway_when_the_runner_refuses_the_report():
    # Arrange
    runner = FakeRunner(answer={"status": "refused", "code": "CF207", "message": "no"})
    target = ReportStopFailureUseCase(runner)

    # Act
    result = target.execute(
        ReportStopFailureRequest.from_hook_input({"session_id": "s", "error": "rate_limit"})
    )

    # Assert
    assert result.stdout is None
