import json
from datetime import UTC, datetime

from celestia.shared.domain.entities.meter import MeterReading
from celestia.shared.files.repositories.file_meter_repository import FileMeterRepository

NOW = datetime(2026, 11, 2, 9, 12, 30, tzinfo=UTC)


def _reading(session_id="6f1c2d3e", cost_usd=3.41):
    return MeterReading(session_id=session_id, cost_usd=cost_usd, written_at=NOW)


def test_should_write_the_reading_atomically_when_the_status_line_saves_it(tmp_path):
    # Arrange
    target = FileMeterRepository(tmp_path / "meter")
    reading = _reading()

    # Act
    target.save(reading)

    # Assert
    folder = tmp_path / "meter"
    assert [path.name for path in folder.iterdir()] == ["6f1c2d3e.json"]
    assert json.loads((folder / "6f1c2d3e.json").read_text(encoding="utf-8")) == reading.to_document()


def test_should_replace_the_previous_reading_when_one_session_saves_twice(tmp_path):
    # Arrange
    target = FileMeterRepository(tmp_path / "meter")
    target.save(_reading(cost_usd=1.0))

    # Act
    target.save(_reading(cost_usd=2.0))

    # Assert
    assert [reading.cost_usd for reading in target.readings()] == [2.0]


def test_should_read_every_session_when_the_folder_holds_several(tmp_path):
    # Arrange
    target = FileMeterRepository(tmp_path / "meter")
    target.save(_reading(session_id="a", cost_usd=1.0))
    target.save(_reading(session_id="b", cost_usd=2.0))

    # Act
    result = target.readings()

    # Assert
    assert sorted((reading.session_id, reading.cost_usd) for reading in result) == [("a", 1.0), ("b", 2.0)]


def test_should_skip_a_file_that_is_not_a_reading_when_the_folder_holds_one(tmp_path):
    # Arrange
    folder = tmp_path / "meter"
    folder.mkdir()
    (folder / "broken.json").write_text("{", encoding="utf-8")
    (folder / "foreign.json").write_text('{"hello": 1}', encoding="utf-8")
    target = FileMeterRepository(folder)

    # Act
    result = target.readings()

    # Assert
    assert result == []


def test_should_skip_the_runner_state_file_when_it_sits_beside_the_readings(tmp_path):
    # Arrange
    target = FileMeterRepository(tmp_path / "meter")
    target.save(_reading())
    (tmp_path / "meter" / "6f1c2d3e.state.json").write_text('{"checkpoint_due": true}', encoding="utf-8")

    # Act
    result = target.readings()

    # Assert
    assert [reading.session_id for reading in result] == ["6f1c2d3e"]


def test_should_skip_a_document_named_after_another_session_when_the_file_name_disagrees(tmp_path):
    # Arrange
    folder = tmp_path / "meter"
    folder.mkdir()
    document = _reading(session_id="other").to_document()
    (folder / "6f1c2d3e.json").write_text(json.dumps(document), encoding="utf-8")
    target = FileMeterRepository(folder)

    # Act
    result = target.readings()

    # Assert
    assert result == []


def test_should_read_no_reading_when_the_folder_does_not_exist(tmp_path):
    # Arrange
    target = FileMeterRepository(tmp_path / "missing")

    # Act
    result = target.readings()

    # Assert
    assert result == []
