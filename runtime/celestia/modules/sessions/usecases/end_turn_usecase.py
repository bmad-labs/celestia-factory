"""FR-34, AD-26: `celestia turn done` records that nothing comes next.

The record is the Agent's own outcome: the transport marks it too, so the next turn check allows the stop.
"""

from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.sessions.models.requests.end_turn_request import EndTurnRequest
from celestia.modules.sessions.models.responses.record_response import RecordResponse
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.record_files import record_source
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

TURNS = "turns"
TURN_ENDED = "turn.ended"
NONE = "none"


class EndTurnUseCase:
    """`agent.turn.done`: append `turn.ended` `next: none` with the Agent's reason, and answer its id."""

    def __init__(
        self,
        records: RecordRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._records = records
        self._now = now

    def execute(self, request: EndTurnRequest) -> RecordResponse:
        path = record_source(TURNS, agent_id=request.agent_id)
        if path is None:
            raise FactoryError(
                ErrorCode.SESSION_NOT_FACTORY, f"agent.turn.done: {request.agent_id} has no turn log"
            )
        fields = {
            "agent_id": request.agent_id,
            "session_id": request.session_id,
            "next": NONE,
            "reason": request.reason,
        }
        record = self._records.append(
            path, Record.create(request.agent_id, TURN_ENDED, request.request_id, fields, self._now())
        )
        return RecordResponse(record.id)
