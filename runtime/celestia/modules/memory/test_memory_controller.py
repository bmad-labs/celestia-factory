import json
from datetime import UTC, datetime

import pytest

from celestia.modules.memory.memory_controller import MemoryController
from celestia.modules.memory.usecases.add_diary_entry_usecase import AddDiaryEntryUseCase
from celestia.modules.memory.usecases.add_memory_usecase import AddMemoryUseCase
from celestia.modules.memory.usecases.list_memory_usecase import ListMemoryUseCase
from celestia.modules.memory.usecases.retire_memory_usecase import RetireMemoryUseCase
from celestia.modules.memory.usecases.write_handover_usecase import WriteHandoverUseCase
from celestia.modules.reading.models.requests.show_record_request import ShowRecordRequest
from celestia.modules.reading.usecases.restore_read import RestoreRead
from celestia.modules.reading.usecases.show_record_usecase import ShowRecordUseCase
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.json_compaction_state_repository import (
    JsonCompactionStateRepository,
)
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.utils.error_codes import ErrorCode, Status
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
DIARY = "agents/po/diary/entries.jsonl"
MEMORY = "agents/po/memory/entries.jsonl"
HANDOVER = "agents/po/handover/notes.jsonl"
CALLER = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")


@pytest.fixture
def target(tmp_path):
    records = JsonlRecordRepository(
        tmp_path, FileWriteJournal(tmp_path / "journal.txt"), JsonschemaValidator(), lambda: NOW
    )
    return MemoryController(
        AddDiaryEntryUseCase(records, lambda: NOW),
        AddMemoryUseCase(records, lambda: NOW),
        ListMemoryUseCase(records),
        RetireMemoryUseCase(records, tmp_path, lambda: NOW),
        WriteHandoverUseCase(records, lambda: NOW),
    )


def _lines(root, path):
    return [json.loads(line) for line in (root / path).read_text().splitlines()]


def test_should_write_a_valid_diary_line_stamped_with_the_caller_when_a_decision_is_added(target, tmp_path):
    # Arrange
    params = {
        "request_id": "po:diary:0042",
        "entry": "decision",
        "text": "Pin the login form to five tries.",
        "reason": "The Blueprint's security section says so.",
        "story_id": "1-2",
    }

    # Act
    response = target.diary_add(CALLER, params)

    # Assert
    [line] = _lines(tmp_path, DIARY)
    assert response.status is Status.OK
    assert response.data == {"record_id": line["id"]}
    assert (line["agent"], line["kind"]) == ("po", "diary.decision")


def test_should_answer_the_note_when_it_was_added_and_listed(target):
    # Arrange
    params = {"request_id": "po:memory:0003", "topic": "error messages", "text": "Check every error path."}

    # Act
    added = target.memory_add(CALLER, params)
    listed = target.memory_list(CALLER, {})

    # Assert
    [entry] = listed.data["entries"]
    assert entry == {
        "id": added.data["record_id"],
        "topic": "error messages",
        "text": "Check every error path.",
        "time": "2026-11-02T09:00:00.000Z",
    }


def test_should_answer_no_note_when_the_note_was_retired(target):
    # Arrange
    added = target.memory_add(
        CALLER, {"request_id": "po:memory:0003", "topic": "error messages", "text": "Check every error path."}
    )
    retired = {
        "request_id": "po:memory:0009",
        "retires": added.data["record_id"],
        "reason": "The linter checks it now.",
    }

    # Act
    target.memory_retire(CALLER, retired)
    listed = target.memory_list(CALLER, {})

    # Assert
    assert listed.data == {"entries": []}


def test_should_answer_the_first_record_when_the_same_write_is_sent_twice(target):
    # Arrange
    params = {"request_id": "po:memory:0003", "topic": "error messages", "text": "Check every error path."}

    # Act
    first = target.memory_add(CALLER, params)
    second = target.memory_add(CALLER, params)

    # Assert
    assert first.data == second.data


def test_should_refuse_cf104_when_a_request_id_comes_back_with_other_fields(target):
    # Arrange
    target.memory_add(
        CALLER, {"request_id": "po:memory:0003", "topic": "error messages", "text": "Check every error path."}
    )
    changed = {"request_id": "po:memory:0003", "topic": "other topic", "text": "A different note."}

    # Act
    act = lambda: target.memory_add(CALLER, changed)

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.REQUEST_ID_REUSED


def test_should_write_one_line_when_a_note_is_retired(target, tmp_path):
    # Arrange
    added = target.memory_add(
        CALLER, {"request_id": "po:memory:0003", "topic": "error messages", "text": "Check every error path."}
    )
    retired = {
        "request_id": "po:memory:0009",
        "retires": added.data["record_id"],
        "reason": "The linter checks it now.",
    }

    # Act
    target.memory_retire(CALLER, retired)

    # Assert
    assert [line["kind"] for line in _lines(tmp_path, MEMORY)] == ["memory.added", "memory.retired"]


def test_should_append_one_handover_written_record_to_the_callers_own_file_when_a_story_note_is_written(
    target, tmp_path
):
    # Arrange
    params = {
        "request_id": "po:handover:2-4",
        "scope": "story",
        "story_id": "2-4",
        "text": "## In progress\n- the handover write is done\n## Next start\n- Story 2.5",
    }

    # Act
    response = target.handover_write(CALLER, params)

    # Assert
    [line] = _lines(tmp_path, HANDOVER)
    assert response.status is Status.OK
    assert response.data == {"record_id": line["id"]}
    assert (line["agent"], line["kind"]) == ("po", "handover.written")
    assert (line["scope"], line["story_id"]) == ("story", "2-4")


def test_should_append_a_checkpoint_with_no_work_unit_when_the_runner_asked_for_one(target, tmp_path):
    # Arrange
    params = {
        "request_id": "po:checkpoint:0003",
        "scope": "checkpoint",
        "text": "## Doing\n- merging 2-4\n## Next\n- claim 2-5",
    }

    # Act
    target.handover_write(CALLER, params)

    # Assert
    [line] = _lines(tmp_path, HANDOVER)
    assert line["scope"] == "checkpoint"
    assert "work_unit" not in line and "story_id" not in line


def test_should_refuse_cf101_when_the_scope_is_not_epic_story_or_checkpoint(target, tmp_path):
    # Arrange
    params = {"request_id": "po:handover:0004", "scope": "chapter", "text": "A note."}

    # Act
    act = lambda: target.handover_write(CALLER, params)

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.INPUT_INVALID
    assert not (tmp_path / HANDOVER).exists()


def test_should_refuse_cf101_when_an_epic_note_carries_no_work_unit(target):
    # Arrange
    params = {"request_id": "po:handover:0005", "scope": "epic", "text": "## Next start\n- epic-2"}

    # Act
    act = lambda: target.handover_write(CALLER, params)

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.INPUT_INVALID
    assert "work_unit" in caught.value.message


def test_should_answer_the_whole_note_when_records_show_reads_its_id(target, tmp_path):
    # Arrange
    written = target.handover_write(
        CALLER,
        {
            "request_id": "po:handover:2-4",
            "scope": "epic",
            "work_unit": "epic-2",
            "text": "## Decisions\n- the boot reads the note first",
        },
    )
    records = JsonlRecordRepository(
        tmp_path, FileWriteJournal(tmp_path / "journal.txt"), JsonschemaValidator(), lambda: NOW
    )
    show = ShowRecordUseCase(
        records, tmp_path, RestoreRead(JsonCompactionStateRepository(tmp_path / "meter"))
    )
    params = {"record": "handover", "id": written.data["record_id"]}

    # Act
    presented = show.execute(ShowRecordRequest.from_params(params))

    # Assert
    assert presented.to_data() == {
        "record": {
            "id": written.data["record_id"],
            "time": "2026-11-02T09:00:00.000Z",
            "agent": "po",
            "kind": "handover.written",
            "request_id": "po:handover:2-4",
            "scope": "epic",
            "work_unit": "epic-2",
            "text": "## Decisions\n- the boot reads the note first",
        }
    }
