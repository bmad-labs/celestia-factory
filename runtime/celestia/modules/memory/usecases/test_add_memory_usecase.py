from datetime import UTC, datetime

import pytest

from celestia.modules.memory.models.requests.add_memory_request import AddMemoryRequest
from celestia.modules.memory.usecases.add_memory_usecase import AddMemoryUseCase
from celestia.modules.memory.usecases.fakes import FakeRecords
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
REVIEW_LEAD_MEMORY = "agents/review-lead/memory/entries.jsonl"
CALLER = Caller("review-lead", Role.REVIEW_LEAD, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
PARAMS = {
    "request_id": "review-lead:memory:0003",
    "topic": "error messages",
    "text": "Labs often return raw exception text to the UI; check every new error path.",
}


def _target(records: FakeRecords) -> AddMemoryUseCase:
    return AddMemoryUseCase(records, lambda: NOW)


def test_should_append_one_memory_added_record_to_the_callers_own_file_when_a_note_is_added():
    # Arrange
    records = FakeRecords()
    target = _target(records)

    # Act
    presenter = target.execute(AddMemoryRequest.from_params(PARAMS, CALLER))

    # Assert
    [(path, record)] = records.appended
    assert (path, record.kind, record.agent) == (REVIEW_LEAD_MEMORY, "memory.added", "review-lead")
    assert record.fields == {
        "topic": "error messages",
        "text": "Labs often return raw exception text to the UI; check every new error path.",
    }
    assert presenter.to_data() == {"record_id": record.id}


def test_should_keep_the_evidence_when_a_note_carries_it():
    # Arrange
    records = FakeRecords()
    target = _target(records)
    params = {**PARAMS, "evidence": ["https://github.com/tannt/shop/pull/40"]}

    # Act
    target.execute(AddMemoryRequest.from_params(params, CALLER))

    # Assert
    [(_, record)] = records.appended
    assert record.fields["evidence"] == ["https://github.com/tannt/shop/pull/40"]


def test_should_refuse_cf207_when_the_caller_is_not_a_factory_session():
    # Arrange
    user = Caller()

    # Act
    act = lambda: AddMemoryRequest.from_params(PARAMS, user)

    # Assert
    with pytest.raises(FactoryError) as caught:
        act()
    assert caught.value.error_code is ErrorCode.SESSION_NOT_FACTORY
