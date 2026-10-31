import json
from datetime import UTC, datetime

from celestia.modules.control.usecases.fakes import FakeRegistry
from celestia.modules.metering.models.requests.write_meter_reading_request import (
    WriteMeterReadingRequest,
)
from celestia.modules.metering.usecases.fakes import FakeMeters
from celestia.modules.metering.usecases.write_meter_reading_usecase import WriteMeterReadingUseCase
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role

NOW = datetime(2026, 11, 2, 9, 12, 30, tzinfo=UTC)
SESSION_ID = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
STATUS_LINE = {
    "session_id": SESSION_ID,
    "model": {"id": "claude-sonnet-5-5"},
    "cost": {"total_cost_usd": 3.41},
    "context_window": {"used_percentage": 22},
    "rate_limits": {"five_hour": {"used_percentage": 37.5, "resets_at": 1793635200}},
}


def _target(meters=None, registry=None):
    return WriteMeterReadingUseCase(
        meters or FakeMeters(),
        registry
        or FakeRegistry(
            [
                make_session(
                    agent_id="lab-1-dev",
                    role=Role.DEV,
                    session_id=SESSION_ID,
                    pid=48211,
                    display_name="Albedo",
                )
            ]
        ),
        now=lambda: NOW,
    )


def test_should_print_the_line_and_write_the_reading_when_the_status_line_is_a_factory_session():
    # Arrange
    meters = FakeMeters()
    target = _target(meters)

    # Act
    result = target.execute(WriteMeterReadingRequest.from_text(json.dumps(STATUS_LINE)))

    # Assert
    assert result.line == "Albedo · $3.41 · ctx 22 · 5h 37.5"
    assert [(reading.session_id, reading.cost_usd) for reading in meters.saved] == [(SESSION_ID, 3.41)]
    assert meters.saved[0].written_at == NOW


def test_should_print_a_dash_and_write_nothing_when_the_input_is_not_json():
    # Arrange
    meters = FakeMeters()
    target = _target(meters)

    # Act
    result = target.execute(WriteMeterReadingRequest.from_text("not json"))

    # Assert
    assert result.line == "—"
    assert meters.saves == 0


def test_should_print_a_dash_and_write_nothing_when_the_json_names_no_session():
    # Arrange
    meters = FakeMeters()
    target = _target(meters)

    # Act
    result = target.execute(WriteMeterReadingRequest.from_text('{"cost": {"total_cost_usd": 1}}'))

    # Assert
    assert result.line == "—"
    assert meters.saves == 0


def test_should_print_the_line_anyway_when_the_write_fails():
    # Arrange
    meters = FakeMeters(error=OSError("the disk is full"))
    target = _target(meters)

    # Act
    result = target.execute(WriteMeterReadingRequest.from_text(json.dumps(STATUS_LINE)))

    # Assert
    assert result.line == "Albedo · $3.41 · ctx 22 · 5h 37.5"


def test_should_show_part_of_the_session_id_when_the_registry_does_not_know_it():
    # Arrange
    target = _target(registry=FakeRegistry())

    # Act
    result = target.execute(WriteMeterReadingRequest.from_text(json.dumps(STATUS_LINE)))

    # Assert
    assert result.line == "6f1c2d3e · $3.41 · ctx 22 · 5h 37.5"


def test_should_show_a_dash_for_a_missing_window_and_context_when_the_status_line_has_neither():
    # Arrange
    target = _target()
    document = {"session_id": SESSION_ID, "cost": {"total_cost_usd": 0}}

    # Act
    result = target.execute(WriteMeterReadingRequest.from_text(json.dumps(document)))

    # Assert
    assert result.line == "Albedo · $0.00 · ctx — · 5h —"
