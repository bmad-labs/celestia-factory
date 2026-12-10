"""Story 9.19: `celestia turn done` writes `turn.ended` `next: none` (FR-34)."""

from datetime import UTC, datetime

from celestia.modules.sessions.models.requests.end_turn_request import EndTurnRequest
from celestia.modules.sessions.usecases.end_turn_usecase import EndTurnUseCase
from celestia.modules.sessions.usecases.fakes import FakeRecords
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller

DM = "delivery-manager"
SESSION = "7a2b3c4d-5e6f-4a7b-8c9d-0e1f2a3b4c5d"
NOW = datetime(2026, 12, 6, 2, 41, 2, tzinfo=UTC)
TURNS = f"agents/{DM}/turns.jsonl"
REASON = "The DM's message was a thank-you; no PR waits for my review."


def _request() -> EndTurnRequest:
    caller = Caller(DM, Role.DELIVERY_MANAGER, SESSION)
    return EndTurnRequest.from_params({"request_id": "delivery-manager:turn:0001", "reason": REASON}, caller)


def test_should_write_turn_ended_none_with_the_reason_when_turn_done_is_called():
    # Arrange
    records = FakeRecords()
    target = EndTurnUseCase(records, now=lambda: NOW)

    # Act
    result = target.execute(_request())

    # Assert
    [(path, record)] = records.appended
    assert path == TURNS
    assert (record.agent, record.kind) == (DM, "turn.ended")
    assert record.fields == {
        "agent_id": DM,
        "session_id": SESSION,
        "next": "none",
        "reason": REASON,
    }
    assert result.to_data() == {"record_id": record.id}


def test_should_return_the_first_record_when_the_request_id_repeats():
    # Arrange
    records = FakeRecords()
    target = EndTurnUseCase(records, now=lambda: NOW)

    # Act
    first = target.execute(_request())
    second = target.execute(_request())

    # Assert
    assert first == second
    assert len(records.appended) == 1
