import json
import os
from datetime import UTC, datetime

import pytest

from celestia.shared.files.repositories.json_snapshot_repository import JsonSnapshotRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, 0, 250000, tzinfo=UTC)
OLD_CONTROL = {"paused": False}
NEW_CONTROL = {"paused": True}


class FakeWriteJournal:
    """Records each noted path and, when given the `.factory/` root, the file's content at that moment."""

    def __init__(self, factory_root=None):
        self.factory_root = factory_root
        self.noted = []
        self.content_at_note = []

    def note(self, path):
        self.noted.append(path)
        if self.factory_root is not None:
            file_path = self.factory_root / path
            self.content_at_note.append(file_path.read_text() if file_path.exists() else None)


def _repository(factory_root, journal=None):
    return JsonSnapshotRepository(factory_root, journal or FakeWriteJournal(), lambda: NOW)


def test_should_archive_the_old_version_then_write_the_new_one_when_a_snapshot_is_replaced(tmp_path):
    # Arrange
    (tmp_path / "control.json").write_text(json.dumps(OLD_CONTROL), encoding="utf-8")
    target = _repository(tmp_path)

    # Act
    target.replace("control.json", NEW_CONTROL)

    # Assert
    archived = tmp_path / "archive/control/20261102T090000250000Z.json"
    assert json.loads(archived.read_text(encoding="utf-8")) == OLD_CONTROL
    assert target.read("control.json") == NEW_CONTROL
    assert sorted(path.name for path in tmp_path.iterdir()) == ["archive", "control.json"]


def test_should_write_without_an_archive_when_the_snapshot_is_new(tmp_path):
    # Arrange
    target = _repository(tmp_path)

    # Act
    target.replace("budget.json", {"guard": "normal"})

    # Assert
    assert target.read("budget.json") == {"guard": "normal"}
    assert not (tmp_path / "archive").exists()


def test_should_keep_every_old_version_when_two_replaces_share_one_time(tmp_path):
    # Arrange
    target = _repository(tmp_path)
    target.replace("control.json", {"version": 1})
    target.replace("control.json", {"version": 2})

    # Act
    target.replace("control.json", {"version": 3})

    # Assert
    archived = sorted((tmp_path / "archive/control").iterdir())
    assert [json.loads(path.read_text(encoding="utf-8")) for path in archived] == [
        {"version": 1},
        {"version": 2},
    ]
    assert [path.name for path in archived] == ["20261102T090000250000Z.json", "20261102T090000250001Z.json"]


def test_should_fsync_the_temp_file_before_the_rename_when_a_snapshot_is_replaced(tmp_path, monkeypatch):
    # Arrange
    calls = []
    real_fsync, real_replace = os.fsync, os.replace
    monkeypatch.setattr(os, "fsync", lambda fd: calls.append("fsync") or real_fsync(fd))
    monkeypatch.setattr(
        os, "replace", lambda source, target: calls.append("rename") or real_replace(source, target)
    )
    target = _repository(tmp_path)

    # Act
    target.replace("control.json", NEW_CONTROL)

    # Assert
    assert calls == ["fsync", "rename", "fsync"]


def test_should_return_none_when_the_snapshot_was_never_written(tmp_path):
    # Arrange
    target = _repository(tmp_path)

    # Act
    document = target.read("contacts.json")

    # Assert
    assert document is None


@pytest.mark.parametrize(("body", "shape"), [("null", "NoneType"), ("[]", "list"), ("5", "int")])
def test_should_refuse_a_snapshot_that_exists_without_a_json_object(tmp_path, body, shape):
    # Arrange
    (tmp_path / "control.json").write_text(body, encoding="utf-8")
    target = _repository(tmp_path)

    # Act
    act = lambda: target.read("control.json")

    # Assert
    with pytest.raises(ValueError) as refused:
        act()
    assert (shape in str(refused.value), "control.json" in str(refused.value)) == (True, True)


def test_should_answer_the_document_when_it_exists_and_holds_an_object(tmp_path):
    # Arrange
    (tmp_path / "control.json").write_text(json.dumps(OLD_CONTROL), encoding="utf-8")
    target = _repository(tmp_path)

    # Act
    document = target.read("control.json")

    # Assert
    assert document == OLD_CONTROL


@pytest.mark.parametrize("name", ["../control.json", "control.jsonl", "archive/control/x.json"])
def test_should_refuse_with_cf101_when_the_name_leaves_the_snapshot_files(tmp_path, name):
    # Arrange
    target = _repository(tmp_path / ".factory")

    # Act
    act = lambda: target.replace(name, NEW_CONTROL)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID


def test_should_leave_no_archive_entry_when_the_document_cannot_be_serialized(tmp_path):
    # Arrange
    target = _repository(tmp_path)
    target.replace("control.json", OLD_CONTROL)

    # Act
    act = lambda: target.replace("control.json", {"paused": object()})

    # Assert
    with pytest.raises(TypeError):
        act()
    assert not (tmp_path / "archive").exists()
    assert target.read("control.json") == OLD_CONTROL


def test_should_note_the_name_in_the_write_journal_when_a_snapshot_is_replaced(tmp_path):
    # Arrange
    journal = FakeWriteJournal()
    target = _repository(tmp_path, journal)

    # Act
    target.replace("control.json", NEW_CONTROL)

    # Assert
    assert journal.noted == ["control.json"]


def test_should_note_the_name_before_the_document_is_on_disk_when_a_snapshot_is_replaced(tmp_path):
    # Arrange
    (tmp_path / "control.json").write_text(json.dumps(OLD_CONTROL), encoding="utf-8")
    journal = FakeWriteJournal(tmp_path)
    target = _repository(tmp_path, journal)

    # Act
    target.replace("control.json", NEW_CONTROL)

    # Assert
    assert journal.content_at_note == [json.dumps(OLD_CONTROL)]
