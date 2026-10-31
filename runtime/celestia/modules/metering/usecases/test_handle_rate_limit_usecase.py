from datetime import UTC, datetime, timedelta

from celestia.modules.control.usecases.fakes import FakeBus, FakeConfig, FakeSnapshots
from celestia.modules.metering.models.requests.handle_rate_limit_request import HandleRateLimitRequest
from celestia.modules.metering.usecases.fakes import FakeMeters
from celestia.modules.metering.usecases.handle_rate_limit_usecase import (
    BUDGET,
    REASON,
    SCOPE,
    HandleRateLimitUseCase,
)
from celestia.shared.domain.entities.meter import MeterReading, RateWindow

NOW = datetime(2026, 11, 2, 9, 12, 30, tzinfo=UTC)
RESET = datetime(2026, 11, 2, 14, 0, tzinfo=UTC)
LATER = datetime(2026, 11, 6, tzinfo=UTC)


def _reading(five_reset=RESET, seven_reset=LATER):
    return MeterReading(
        session_id="6f1c2d3e",
        cost_usd=1.0,
        written_at=NOW,
        five_hour=RateWindow(100.0, five_reset),
        seven_day=RateWindow(20.0, seven_reset),
    )


def _config(line=80.0):
    class Factory:
        budget_usd_per_day = line

    class Config:
        factory = Factory()

    return FakeConfig(Config())


def _target(readings=(), snapshots=None, bus=None):
    return HandleRateLimitUseCase(
        bus or FakeBus(),
        FakeMeters(readings),
        snapshots or FakeSnapshots(),
        _config(),
        now=lambda: NOW,
    )


def _request(**changes):
    params = {"session_id": "6f1c2d3e", "error": "rate_limit"}
    params.update(changes)
    return HandleRateLimitRequest.from_params(params)


def test_should_pause_with_the_rate_limit_words_when_the_failure_is_a_rate_limit():
    # Arrange
    bus = FakeBus()
    target = _target([_reading()], bus=bus)

    # Act
    result = target.execute(_request())

    # Assert
    assert [command.scope for command in bus.commands] == [SCOPE]
    assert bus.commands[0].reason == REASON
    assert result.guard == "rate-limited"


def test_should_record_the_earliest_reset_of_the_meter_readings_when_the_hook_names_none():
    # Arrange
    snapshots = FakeSnapshots()
    target = _target([_reading()], snapshots=snapshots)

    # Act
    target.execute(_request())

    # Assert
    assert snapshots.documents[BUDGET]["guard"] == "rate-limited"
    assert snapshots.documents[BUDGET]["rate_limited_until"] == "2026-11-02T14:00:00Z"


def test_should_take_the_reset_the_hook_names_when_it_names_one():
    # Arrange
    snapshots = FakeSnapshots()
    target = _target([_reading()], snapshots=snapshots)

    # Act
    target.execute(_request(resets_at="2026-11-02T12:00:00Z"))

    # Assert
    assert snapshots.documents[BUDGET]["rate_limited_until"] == "2026-11-02T12:00:00Z"


def test_should_record_no_wait_end_when_no_reset_is_known():
    # Arrange
    snapshots = FakeSnapshots()
    target = _target([], snapshots=snapshots)

    # Act
    target.execute(_request())

    # Assert
    assert snapshots.documents[BUDGET]["guard"] == "rate-limited"
    assert "rate_limited_until" not in snapshots.documents[BUDGET]


def test_should_ignore_a_window_whose_reset_is_already_past_when_the_wait_ends():
    # Arrange
    snapshots = FakeSnapshots()
    target = _target([_reading(five_reset=NOW - timedelta(minutes=1))], snapshots=snapshots)

    # Act
    target.execute(_request())

    # Assert
    assert snapshots.documents[BUDGET]["rate_limited_until"] == "2026-11-06T00:00:00Z"


def test_should_pause_nothing_when_the_turn_failed_for_another_reason():
    # Arrange
    bus = FakeBus()
    snapshots = FakeSnapshots()
    target = _target([_reading()], snapshots=snapshots, bus=bus)

    # Act
    result = target.execute(_request(error="overloaded"))

    # Assert
    assert bus.commands == []
    assert snapshots.documents == {}
    assert result.guard == "normal"


def test_should_pause_without_a_recorded_end_when_the_budget_cannot_be_read():
    # Arrange
    from celestia.utils.error_codes import ErrorCode
    from celestia.utils.factory_error import FactoryError

    bus = FakeBus()
    snapshots = FakeSnapshots()
    target = HandleRateLimitUseCase(
        bus,
        FakeMeters([_reading()]),
        snapshots,
        FakeConfig(error=FactoryError(ErrorCode.CONFIG_MISSING)),
        now=lambda: NOW,
    )

    # Act
    target.execute(_request())

    # Assert
    assert [command.scope for command in bus.commands] == [SCOPE]
    assert snapshots.documents == {}
