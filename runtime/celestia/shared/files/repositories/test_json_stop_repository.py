from datetime import UTC, datetime

from celestia.shared.domain.entities.shutdown import SessionShutdown, Shutdown, ShutdownPhase
from celestia.shared.files.repositories.json_stop_repository import JsonStopRepository

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
SHUTDOWN = Shutdown(
    stopping=True,
    started_at=NOW,
    sessions=(SessionShutdown("po", ShutdownPhase.NOTICE, NOW),),
)


def _target(tmp_path):
    return JsonStopRepository(tmp_path / "registry" / "stop.json")


def test_should_answer_no_stop_when_the_file_was_never_written(tmp_path):
    # Arrange
    target = _target(tmp_path)

    # Act
    result = target.read()

    # Assert
    assert result is None


def test_should_read_the_stop_back_when_it_was_saved(tmp_path):
    # Arrange
    target = _target(tmp_path)

    # Act
    target.save(SHUTDOWN)
    result = target.read()

    # Assert
    assert result == SHUTDOWN


def test_should_write_the_registry_file_with_owner_only_permissions_when_a_stop_is_saved(tmp_path):
    # Arrange
    target = _target(tmp_path)

    # Act
    target.save(SHUTDOWN)

    # Assert
    assert (tmp_path / "registry" / "stop.json").stat().st_mode & 0o077 == 0


def test_should_answer_no_stop_when_the_file_does_not_read(tmp_path):
    # Arrange
    target = _target(tmp_path)
    (tmp_path / "registry").mkdir()
    (tmp_path / "registry" / "stop.json").write_text("{not json", encoding="utf-8")

    # Act
    result = target.read()

    # Assert
    assert result is None


def test_should_forget_the_stop_when_it_is_cleared(tmp_path):
    # Arrange
    target = _target(tmp_path)
    target.save(SHUTDOWN)

    # Act
    target.clear()

    # Assert
    assert target.read() is None
    assert not (tmp_path / "registry" / "stop.json").exists()
