import pytest

from celestia.modules.metering import metering_module
from celestia.modules.metering.metering_controller import MeteringController
from celestia.modules.metering.models.requests.sum_meters_request import SumMetersRequest
from celestia.modules.metering.models.responses.meter_response import MeterResponse
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

CALLER = object()


class FakeSumMeters:
    def __init__(self):
        self.calls = 0

    def execute(self, request):
        self.calls += 1
        assert isinstance(request, SumMetersRequest)
        return MeterResponse(1.5, "normal")


class FakeHandleRateLimit:
    def __init__(self):
        self.requests = []

    def execute(self, request):
        self.requests.append(request)
        return MeterResponse()


def _target(sum_meters=None, handle_rate_limit=None):
    return MeteringController(
        sum_meters or FakeSumMeters(),
        handle_rate_limit or FakeHandleRateLimit(),
    )


def test_should_answer_the_days_spend_when_the_tick_runs():
    # Arrange
    target = _target()

    # Act
    result = target.tick()

    # Assert
    assert result.error_code is ErrorCode.OK
    assert result.data == {"spent_usd": 1.5, "guard": "normal", "noticed": [], "resumed": False}


def test_should_pass_the_failure_on_and_answer_no_data_when_stop_failure_is_called():
    # Arrange
    rate_limit = FakeHandleRateLimit()
    target = _target(handle_rate_limit=rate_limit)

    # Act
    result = target.stop_failure(CALLER, {"session_id": "6f1c2d3e", "error": "rate_limit"})

    # Assert
    assert result.data == {}
    assert [(request.session_id, request.error) for request in rate_limit.requests] == [
        ("6f1c2d3e", "rate_limit")
    ]


def test_should_name_both_runner_entries_when_the_module_is_registered():
    # Arrange
    controller = _target()

    # Act
    methods = metering_module.rpc_methods(controller)
    timers = metering_module.timer_entries(controller)

    # Assert
    assert list(methods) == ["hook.stop-failure"]
    assert list(timers) == ["tick"]
    assert list(timers["tick"]) == ["metering.tick"]


def test_should_refuse_with_cf101_when_the_failure_params_have_no_session():
    # Arrange
    target = _target()

    # Act
    act = lambda: target.stop_failure(CALLER, {"error": "rate_limit"})

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
