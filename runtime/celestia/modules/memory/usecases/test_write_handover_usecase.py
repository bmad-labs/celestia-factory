from datetime import UTC, datetime

import pytest

from celestia.modules.memory.models.requests.write_handover_request import WriteHandoverRequest
from celestia.modules.memory.usecases.fakes import FakeRecords
from celestia.modules.memory.usecases.write_handover_usecase import WriteHandoverUseCase
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
PO_HANDOVER = "agents/po/handover/notes.jsonl"
LAB_DEV_HANDOVER = "labs/lab-1/agents/lab-1-dev/handover/notes.jsonl"
CALLER = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
LAB_DEV = Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")


def test_should_append_one_handover_written_record_to_the_callers_own_file_when_an_epic_note_is_written():
    # Arrange
    records = FakeRecords()
    target = WriteHandoverUseCase(records, lambda: NOW)
    params = {
        "request_id": "po:handover:epic-2",
        "scope": "epic",
        "work_unit": "epic-2",
        "text": "## Next start\n- Story 2.5",
    }

    # Act
    presenter = target.execute(WriteHandoverRequest.from_params(params, CALLER))

    # Assert
    [(path, record)] = records.appended
    assert (path, record.kind, record.agent) == (PO_HANDOVER, "handover.written", "po")
    assert record.fields == {
        "scope": "epic",
        "work_unit": "epic-2",
        "text": "## Next start\n- Story 2.5",
    }
    assert presenter.to_data() == {"record_id": record.id}


def test_should_keep_the_story_id_when_a_story_note_is_written():
    # Arrange
    records = FakeRecords()
    target = WriteHandoverUseCase(records, lambda: NOW)
    params = {"request_id": "po:handover:2-4", "scope": "story", "story_id": "2-4", "text": "Done."}

    # Act
    target.execute(WriteHandoverRequest.from_params(params, CALLER))

    # Assert
    [(_, record)] = records.appended
    assert record.fields == {"scope": "story", "story_id": "2-4", "text": "Done."}


def test_should_write_a_checkpoint_to_the_lab_folder_when_a_lab_agent_saves_its_state():
    # Arrange
    records = FakeRecords()
    target = WriteHandoverUseCase(records, lambda: NOW)
    params = {"request_id": "lab-1-dev:checkpoint:0001", "scope": "checkpoint", "text": "## Doing\n- 2-4"}

    # Act
    target.execute(WriteHandoverRequest.from_params(params, LAB_DEV))

    # Assert
    [(path, record)] = records.appended
    assert (path, record.agent) == (LAB_DEV_HANDOVER, "lab-1-dev")
    assert record.fields == {"scope": "checkpoint", "text": "## Doing\n- 2-4"}


def test_should_refuse_cf207_when_the_caller_is_not_a_factory_session():
    # Arrange
    user = Caller()
    params = {"request_id": "po:handover:0001", "scope": "checkpoint", "text": "A note."}

    # Act
    act = lambda: WriteHandoverRequest.from_params(params, user)

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.SESSION_NOT_FACTORY
