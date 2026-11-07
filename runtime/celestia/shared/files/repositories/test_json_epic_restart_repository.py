from datetime import UTC, datetime

import pytest

from celestia.shared.domain.entities.epic_restart_ask import EpicRestartAsk
from celestia.shared.files.repositories.json_epic_restart_repository import (
    JsonEpicRestartRepository,
)

NOW = datetime(2026, 11, 7, 9, 0, tzinfo=UTC)
ASK = EpicRestartAsk("epic-6", "6-2", NOW, 3)


def _target(tmp_path):
    return JsonEpicRestartRepository(tmp_path / "registry" / "epic-restart.json")


def test_should_answer_no_ask_when_the_file_was_never_written(tmp_path):
    # Arrange
    target = _target(tmp_path)

    # Act
    result = target.read()

    # Assert
    assert result == ()


def test_should_read_the_asks_back_when_they_were_saved(tmp_path):
    # Arrange
    target = _target(tmp_path)

    # Act
    target.save((ASK,))
    result = target.read()

    # Assert
    assert result == (ASK,)


def test_should_raise_and_keep_the_file_when_it_does_not_read(tmp_path):
    # Arrange
    target = _target(tmp_path)
    path = tmp_path / "registry" / "epic-restart.json"
    path.parent.mkdir()
    path.write_text("{not json", encoding="utf-8")
    act = lambda: target.read()

    # Act
    with pytest.raises(ValueError):
        act()

    # Assert
    assert path.read_text(encoding="utf-8") == "{not json"


def test_should_forget_the_ask_when_an_empty_list_is_saved(tmp_path):
    # Arrange
    target = _target(tmp_path)
    target.save((ASK,))

    # Act
    target.save(())

    # Assert
    assert target.read() == ()
    assert not (tmp_path / "registry" / "epic-restart.json").exists()


def test_should_write_the_registry_file_with_owner_only_permissions_when_an_ask_is_saved(tmp_path):
    # Arrange
    target = _target(tmp_path)

    # Act
    target.save((ASK,))

    # Assert
    assert (tmp_path / "registry" / "epic-restart.json").stat().st_mode & 0o077 == 0
