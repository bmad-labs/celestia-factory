from datetime import UTC, datetime

import pytest

from celestia.modules.reading.models.presenters.records_presenter import DONE
from celestia.modules.reading.models.requests.show_record_request import ShowRecordRequest
from celestia.modules.reading.usecases.fakes import FakeRecords
from celestia.modules.reading.usecases.restore_read import RestoreRead
from celestia.modules.reading.usecases.show_record_usecase import ShowRecordUseCase
from celestia.shared.domain.entities.compaction_state import CompactionState
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.compaction_phase import CompactionPhase
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.record_read import CHARACTERS_PER_TOKEN, OUTPUT_TOKEN_CAP
from celestia.shared.domain.types.caller import Caller
from celestia.shared.files.repositories.json_compaction_state_repository import (
    JsonCompactionStateRepository,
)
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
NOTE_ID = "0199a6f0-0001-7000-8000-000000000001"
SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"


def _checkpoint_note() -> Record:
    """The checkpoint of this session: the record a restore read names."""
    return Record(
        NOTE_ID,
        "2026-11-02T09:00:00.000Z",
        "po",
        "handover.written",
        "po:checkpoint:0001",
        {"scope": "checkpoint", "text": "## Doing\n- merging 1-2"},
    )


def _note(agent_id: str = "lab-1-dev") -> Record:
    return Record.create(
        agent_id,
        "handover.written",
        f"{agent_id}:handover:0001",
        {"scope": "story", "text": "Story 1-2: the counter goes in the auth service."},
        NOW,
    )


def test_should_find_the_note_when_only_another_agents_folder_holds_it(tmp_path):
    # Arrange
    note = _note()
    folder = tmp_path / "labs/lab-1/agents/lab-1-dev/handover"
    folder.mkdir(parents=True)
    (folder / "notes.jsonl").touch()
    records = FakeRecords({"labs/lab-1/agents/lab-1-dev/handover/notes.jsonl": [note]})
    target = ShowRecordUseCase(
        records, tmp_path, RestoreRead(JsonCompactionStateRepository(tmp_path / "meter"))
    )
    request = ShowRecordRequest.from_params({"record": "handover", "id": note.id})

    # Act
    presenter = target.execute(request)

    # Assert
    assert presenter.to_data() == {"record": note.to_dict()}


def test_should_answer_the_file_when_a_snapshot_path_is_shown(tmp_path):
    # Arrange
    (tmp_path / "budget.json").write_text('{"day": "2026-11-02", "spent_usd": 31.4}')
    target = ShowRecordUseCase(
        FakeRecords(), tmp_path, RestoreRead(JsonCompactionStateRepository(tmp_path / "meter"))
    )
    request = ShowRecordRequest.from_params({"path": "budget.json"})

    # Act
    presenter = target.execute(request)

    # Assert
    assert presenter.to_data() == {
        "path": "budget.json",
        "text": '{"day": "2026-11-02", "spent_usd": 31.4}',
    }


def test_should_cut_the_snapshot_at_the_token_cap_when_the_file_is_large(tmp_path):
    # Arrange
    text = "x" * (OUTPUT_TOKEN_CAP * CHARACTERS_PER_TOKEN + 500)
    (tmp_path / "sessions.json").write_text(text)
    target = ShowRecordUseCase(
        FakeRecords(), tmp_path, RestoreRead(JsonCompactionStateRepository(tmp_path / "meter"))
    )

    # Act
    presenter = target.execute(ShowRecordRequest.from_params({"path": "sessions.json"}))

    # Assert
    assert presenter.text == text[: OUTPUT_TOKEN_CAP * CHARACTERS_PER_TOKEN]
    assert presenter.message.startswith(f"Stopped at the {OUTPUT_TOKEN_CAP:,}-token cap")
    assert presenter.message.endswith("the rest is cut")


def test_should_answer_the_snapshot_whole_when_the_file_fits_the_cap(tmp_path):
    # Arrange
    text = "x" * (OUTPUT_TOKEN_CAP * CHARACTERS_PER_TOKEN)
    (tmp_path / "control.json").write_text(text)
    target = ShowRecordUseCase(
        FakeRecords(), tmp_path, RestoreRead(JsonCompactionStateRepository(tmp_path / "meter"))
    )

    # Act
    presenter = target.execute(ShowRecordRequest.from_params({"path": "control.json"}))

    # Assert
    assert presenter.text == text
    assert presenter.message == DONE


def test_should_answer_the_page_when_a_wiki_page_is_shown(tmp_path):
    # Arrange
    (tmp_path / "wiki").mkdir()
    (tmp_path / "wiki/decisions.md").write_text("# Decisions\n")
    target = ShowRecordUseCase(
        FakeRecords(), tmp_path, RestoreRead(JsonCompactionStateRepository(tmp_path / "meter"))
    )

    # Act
    presenter = target.execute(ShowRecordRequest.from_params({"path": "wiki/decisions.md"}))

    # Assert
    assert presenter.to_data() == {"path": "wiki/decisions.md", "text": "# Decisions\n"}


def test_should_refuse_cf102_when_the_id_is_in_no_file_of_the_name(tmp_path):
    # Arrange
    (tmp_path / "agents").mkdir()
    target = ShowRecordUseCase(
        FakeRecords(), tmp_path, RestoreRead(JsonCompactionStateRepository(tmp_path / "meter"))
    )
    request = ShowRecordRequest.from_params({"record": "handover", "id": NOTE_ID})

    # Act
    act = lambda: target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.RECORD_UNKNOWN


def test_should_refuse_cf102_when_the_snapshot_file_does_not_exist(tmp_path):
    # Arrange
    target = ShowRecordUseCase(
        FakeRecords(), tmp_path, RestoreRead(JsonCompactionStateRepository(tmp_path / "meter"))
    )

    # Act
    act = lambda: target.execute(ShowRecordRequest.from_params({"path": "control.json"}))

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.RECORD_UNKNOWN


def test_should_refuse_cf101_when_the_snapshot_path_is_a_log(tmp_path):
    # Arrange
    target = ShowRecordUseCase(
        FakeRecords(), tmp_path, RestoreRead(JsonCompactionStateRepository(tmp_path / "meter"))
    )

    # Act
    act = lambda: target.execute(ShowRecordRequest.from_params({"path": "agents/po/diary/entries.jsonl"}))

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.INPUT_INVALID


def test_should_refuse_cf102_when_a_record_name_is_not_in_the_catalog(tmp_path):
    # Arrange
    target = ShowRecordUseCase(
        FakeRecords(), tmp_path, RestoreRead(JsonCompactionStateRepository(tmp_path / "meter"))
    )

    # Act
    act = lambda: target.execute(ShowRecordRequest.from_params({"record": "nope", "id": NOTE_ID}))

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.RECORD_UNKNOWN


def test_should_refuse_cf101_when_a_record_comes_without_its_id():
    # Arrange
    params = {"record": "handover"}

    # Act
    act = lambda: ShowRecordRequest.from_params(params)

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.INPUT_INVALID


def test_should_refuse_cf101_when_a_path_comes_with_a_record():
    # Arrange
    params = {"record": "diary", "id": NOTE_ID, "path": "control.json"}

    # Act
    act = lambda: ShowRecordRequest.from_params(params)

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.INPUT_INVALID


def _checkpoint_state(tmp_path, phase, checkpoint_id=NOTE_ID):
    states = JsonCompactionStateRepository(tmp_path / "meter")
    states.save(
        CompactionState(
            session_id=SESSION,
            phase=phase,
            checkpoint_due=False,
            written_at=NOW,
            last_checkpoint_id=checkpoint_id,
        )
    )
    return states


def _handover_file(tmp_path, note):
    folder = tmp_path / "agents/po/handover"
    folder.mkdir(parents=True)
    (folder / "notes.jsonl").touch()
    return FakeRecords({"agents/po/handover/notes.jsonl": [note]})


def test_should_end_the_restore_when_the_served_record_is_the_sessions_checkpoint(tmp_path):
    # Arrange
    note = _checkpoint_note()
    states = _checkpoint_state(tmp_path, CompactionPhase.RESTORE_SENT)
    target = ShowRecordUseCase(_handover_file(tmp_path, note), tmp_path, RestoreRead(states))
    request = ShowRecordRequest.from_params({"record": "handover", "id": note.id})

    # Act
    target.execute(request, Caller("po", Role.PO, SESSION))

    # Assert
    saved = states.read(SESSION)
    assert (saved.phase, saved.checkpoint_due) == (CompactionPhase.NORMAL, False)


def test_should_keep_the_restore_step_when_another_record_is_read(tmp_path):
    # Arrange
    other = Record(
        "0199a6f0-0900-7000-8000-000000000900",
        "2026-11-02T09:00:00.000Z",
        "po",
        "handover.written",
        "po:handover:other",
        {"scope": "story", "text": "x"},
    )
    states = _checkpoint_state(tmp_path, CompactionPhase.RESTORE_SENT)
    target = ShowRecordUseCase(_handover_file(tmp_path, other), tmp_path, RestoreRead(states))
    request = ShowRecordRequest.from_params({"record": "handover", "id": other.id})

    # Act
    target.execute(request, Caller("po", Role.PO, SESSION))

    # Assert
    assert states.read(SESSION).phase is CompactionPhase.RESTORE_SENT


def test_should_keep_the_restore_step_when_the_caller_has_no_state(tmp_path):
    # Arrange
    note = _checkpoint_note()
    states = JsonCompactionStateRepository(tmp_path / "meter")
    target = ShowRecordUseCase(_handover_file(tmp_path, note), tmp_path, RestoreRead(states))
    request = ShowRecordRequest.from_params({"record": "handover", "id": note.id})

    # Act
    target.execute(request, Caller("po", Role.PO, SESSION))

    # Assert
    assert states.read(SESSION) is None


def test_should_move_no_step_when_the_read_of_a_plain_note_ends(tmp_path):
    # Arrange
    note = _note()
    states = _checkpoint_state(tmp_path, CompactionPhase.NORMAL)
    target = ShowRecordUseCase(_handover_file(tmp_path, note), tmp_path, RestoreRead(states))
    request = ShowRecordRequest.from_params({"record": "handover", "id": note.id})

    # Act
    target.execute(request, Caller("po", Role.PO, SESSION))

    # Assert
    assert states.read(SESSION).phase is CompactionPhase.NORMAL
