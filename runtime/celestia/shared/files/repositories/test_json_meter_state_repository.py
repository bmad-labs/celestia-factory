from celestia.shared.domain.entities.meter import MeterBaseline, MeterState
from celestia.shared.files.repositories.json_meter_state_repository import (
    JsonMeterStateRepository,
)

STATE = MeterState("2026-11-02", {"6f1c2d3e": MeterBaseline(3.41, 1.0, "2026-11-02", "dev")})


def test_should_read_nothing_when_the_state_file_is_missing(tmp_path):
    # Arrange
    target = JsonMeterStateRepository(tmp_path / "registry" / "meter.json")

    # Act
    result = target.read()

    # Assert
    assert result is None


def test_should_round_trip_the_state_when_it_is_saved_and_read(tmp_path):
    # Arrange
    target = JsonMeterStateRepository(tmp_path / "registry" / "meter.json")

    # Act
    target.save(STATE)
    result = target.read()

    # Assert
    assert result == STATE


def test_should_read_nothing_when_the_file_is_not_meter_state(tmp_path):
    # Arrange
    path = tmp_path / "registry" / "meter.json"
    path.parent.mkdir(parents=True)
    path.write_text('{"day": 1}', encoding="utf-8")
    target = JsonMeterStateRepository(path)

    # Act
    result = target.read()

    # Assert
    assert result is None
