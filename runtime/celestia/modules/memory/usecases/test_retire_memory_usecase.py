from datetime import UTC, datetime

import pytest

from celestia.modules.memory.models.requests.retire_memory_request import RetireMemoryRequest
from celestia.modules.memory.usecases.fakes import FakeRecords
from celestia.modules.memory.usecases.retire_memory_usecase import RetireMemoryUseCase
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
REVIEW_LEAD_MEMORY = "agents/review-lead/memory/entries.jsonl"
NOTE_ID = "0199a6f0-0500-7000-8000-000000000500"
CALLER = Caller("review-lead", Role.REVIEW_LEAD, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
PARAMS = {
    "request_id": "review-lead:memory:0009",
    "retires": NOTE_ID,
    "reason": "The quality contract now has a lint rule for it.",
}


def _note(agent: str = "review-lead") -> Record:
    return Record.create(
        agent,
        "memory.added",
        "review-lead:memory:0003",
        {"topic": "error messages", "text": "Check every new error path."},
        NOW,
    )


def _target(records: FakeRecords, factory_root) -> RetireMemoryUseCase:
    return RetireMemoryUseCase(records, factory_root, lambda: NOW)


def test_should_append_one_memory_retired_record_when_a_note_is_retired(tmp_path):
    # Arrange
    records = FakeRecords()
    target = _target(records, tmp_path)

    # Act
    presenter = target.execute(RetireMemoryRequest.from_params(PARAMS, CALLER))

    # Assert
    [(path, record)] = records.appended
    assert (path, record.kind, record.agent) == (REVIEW_LEAD_MEMORY, "memory.retired", "review-lead")
    assert record.fields == {"retires": NOTE_ID, "reason": "The quality contract now has a lint rule for it."}
    assert presenter.to_data() == {"record_id": record.id}


def test_should_keep_the_note_and_write_one_line_when_a_note_is_retired(tmp_path):
    # Arrange
    note = _note()
    records = FakeRecords({REVIEW_LEAD_MEMORY: [note]})
    target = _target(records, tmp_path)
    params = {**PARAMS, "retires": note.id}

    # Act
    target.execute(RetireMemoryRequest.from_params(params, CALLER))

    # Assert
    assert records.files[REVIEW_LEAD_MEMORY][0] == note
    assert [record.kind for record in records.files[REVIEW_LEAD_MEMORY]] == [
        "memory.added",
        "memory.retired",
    ]


def test_should_still_append_when_the_named_note_is_not_in_the_log(tmp_path):
    # Arrange
    records = FakeRecords()
    target = _target(records, tmp_path)

    # Act
    target.execute(RetireMemoryRequest.from_params(PARAMS, CALLER))

    # Assert
    assert [record.fields["retires"] for _, record in records.appended] == [NOTE_ID]


def test_should_refuse_cf303_when_the_note_belongs_to_another_agent(tmp_path):
    # Arrange
    other = "agents/operations-director/memory/entries.jsonl"
    other_note = _note("operations-director")
    (tmp_path / other).parent.mkdir(parents=True)
    (tmp_path / other).write_text("{}\n")
    records = FakeRecords({other: [other_note]})
    target = _target(records, tmp_path)
    params = {**PARAMS, "retires": other_note.id}

    # Act
    act = lambda: target.execute(RetireMemoryRequest.from_params(params, CALLER))

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.NOT_OWNER
    assert records.appended == []


def test_should_refuse_cf207_when_the_caller_is_not_a_factory_session(tmp_path):
    # Arrange
    user = Caller()

    # Act
    act = lambda: RetireMemoryRequest.from_params(PARAMS, user)

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.SESSION_NOT_FACTORY
