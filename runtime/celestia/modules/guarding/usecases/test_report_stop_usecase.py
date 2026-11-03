import pytest

from celestia.modules.guarding.models.requests.report_stop_request import ReportStopRequest
from celestia.modules.guarding.usecases.report_stop_usecase import ReportStopUseCase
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


def test_should_report_the_session_and_allow_when_a_dev_agent_stops():
    # Arrange
    runner = FakeRunner()
    target = ReportStopUseCase(runner)

    # Act
    result = target.execute(ReportStopRequest.from_hook_input({"session_id": "s"}, {"FACTORY_ROLE": "dev"}))

    # Assert
    assert runner.calls == [("hook.stop", {"session_id": "s"})]
    assert (result.exit_code, result.stdout) == (0, None)


def test_should_report_nothing_when_the_session_is_not_a_dev_agent():
    # Arrange
    runner = FakeRunner()
    target = ReportStopUseCase(runner)

    # Act
    result = target.execute(
        ReportStopRequest.from_hook_input({"session_id": "s"}, {"FACTORY_ROLE": "review-lead"})
    )

    # Assert
    assert (runner.calls, result.exit_code, result.stdout) == ([], 0, None)


def test_should_report_nothing_when_the_session_names_no_role():
    # Arrange
    runner = FakeRunner()
    target = ReportStopUseCase(runner)

    # Act
    result = target.execute(ReportStopRequest.from_hook_input({"session_id": "s"}, {}))

    # Assert
    assert (runner.calls, result.stdout) == ([], None)


def test_should_allow_anyway_when_the_runner_does_not_answer():
    # Arrange
    runner = FakeRunner(error=FactoryError(ErrorCode.RUNNER_UNAVAILABLE))
    target = ReportStopUseCase(runner)

    # Act
    result = target.execute(ReportStopRequest.from_hook_input({"session_id": "s"}, {"FACTORY_ROLE": "dev"}))

    # Assert
    assert (result.exit_code, result.stdout) == (0, None)


def test_should_allow_anyway_when_the_runner_refuses_the_report():
    # Arrange
    runner = FakeRunner(answer={"status": "refused", "code": "CF207", "message": "no"})
    target = ReportStopUseCase(runner)

    # Act
    result = target.execute(ReportStopRequest.from_hook_input({"session_id": "s"}, {"FACTORY_ROLE": "dev"}))

    # Assert
    assert result.stdout is None


def test_should_refuse_cf101_when_the_input_has_no_session_id():
    # Arrange
    target = ReportStopRequest

    # Act
    act = lambda: target.from_hook_input({}, {"FACTORY_ROLE": "dev"})

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
