from datetime import UTC, datetime, timedelta

import pytest

from celestia.modules.memory.models.requests.list_memory_request import ListMemoryRequest
from celestia.modules.memory.usecases.fakes import FakeRecords
from celestia.modules.memory.usecases.list_memory_usecase import ListMemoryUseCase
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.record_read import OUTPUT_TOKEN_CAP
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
PO_MEMORY = "agents/po/memory/entries.jsonl"
CALLER = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")


def _note(sequence: int, length: int = 20) -> Record:
    return Record.create(
        "po",
        "memory.added",
        f"po:memory:{sequence:04d}",
        {"topic": f"topic {sequence}", "text": f"{sequence}:" + "x" * length},
        NOW + timedelta(minutes=sequence),
    )


def _retire(sequence: int, retires: str) -> Record:
    return Record.create(
        "po",
        "memory.retired",
        f"po:memory:9{sequence:03d}",
        {"retires": retires, "reason": "no longer holds"},
        NOW + timedelta(minutes=100 + sequence),
    )


def test_should_answer_the_active_notes_newest_first_when_the_memory_is_listed():
    # Arrange
    newest = _note(2)
    records = FakeRecords({PO_MEMORY: [_note(1), newest]})
    target = ListMemoryUseCase(records)

    # Act
    presenter = target.execute(ListMemoryRequest.of(CALLER))

    # Assert
    assert [entry["topic"] for entry in presenter.to_data()["entries"]] == ["topic 2", "topic 1"]
    assert presenter.to_data()["entries"][0] == {
        "id": newest.id,
        "topic": "topic 2",
        "text": "2:" + "x" * 20,
        "time": "2026-11-02T09:02:00.000Z",
    }


def test_should_answer_no_note_when_the_memory_is_empty():
    # Arrange
    target = ListMemoryUseCase(FakeRecords())

    # Act
    presenter = target.execute(ListMemoryRequest.of(CALLER))

    # Assert
    assert (presenter.to_data(), presenter.message) == ({"entries": []}, "No notes")


def test_should_drop_a_retired_note_when_the_memory_is_listed():
    # Arrange
    first, second = _note(1), _note(2)
    records = FakeRecords({PO_MEMORY: [first, second, _retire(1, first.id)]})
    target = ListMemoryUseCase(records)

    # Act
    presenter = target.execute(ListMemoryRequest.of(CALLER))

    # Assert
    assert [entry["id"] for entry in presenter.to_data()["entries"]] == [second.id]


def test_should_read_the_callers_own_file_when_the_memory_is_listed():
    # Arrange
    records = FakeRecords()
    target = ListMemoryUseCase(records)

    # Act
    target.execute(ListMemoryRequest.of(CALLER))

    # Assert
    assert records.queried == [PO_MEMORY]


def test_should_stop_at_the_token_cap_when_the_memory_is_long():
    # Arrange
    records = FakeRecords({PO_MEMORY: [_note(sequence, 30_000) for sequence in range(1, 9)]})
    target = ListMemoryUseCase(records)

    # Act
    presenter = target.execute(ListMemoryRequest.of(CALLER))

    # Assert
    assert len(presenter.entries) < 8
    assert presenter.message.startswith(f"Stopped at the {OUTPUT_TOKEN_CAP:,}-token cap: returned the newest")


def test_should_keep_the_newest_note_when_the_cap_cuts_the_memory():
    # Arrange
    records = FakeRecords({PO_MEMORY: [_note(sequence, 30_000) for sequence in range(1, 9)]})
    target = ListMemoryUseCase(records)

    # Act
    presenter = target.execute(ListMemoryRequest.of(CALLER))

    # Assert
    assert presenter.entries[0].fields["text"].startswith("8:")


def test_should_refuse_cf207_when_the_caller_is_not_a_factory_session():
    # Arrange
    user = Caller()

    # Act
    act = lambda: ListMemoryRequest.of(user)

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.SESSION_NOT_FACTORY
