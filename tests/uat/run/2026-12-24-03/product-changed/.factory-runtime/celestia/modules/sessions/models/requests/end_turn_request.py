from dataclasses import dataclass
from typing import Any

from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

REASON_LIMIT = 600


@dataclass(frozen=True)
class EndTurnRequest:
    """`agent.turn.done`: nothing comes next after this turn, and why (`_api.json`)."""

    request_id: str
    reason: str
    agent_id: str
    session_id: str

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> EndTurnRequest:
        request_id = params.get("request_id")
        if not isinstance(request_id, str) or not request_id:
            raise FactoryError(
                ErrorCode.INPUT_INVALID, "agent.turn.done: request_id must be a non-empty string"
            )
        reason = params.get("reason")
        if not isinstance(reason, str) or not 1 <= len(reason) <= REASON_LIMIT:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"agent.turn.done: reason must be 1 to {REASON_LIMIT} characters",
            )
        if caller.agent_id is None or caller.session_id is None:
            raise FactoryError(ErrorCode.SESSION_NOT_FACTORY)
        return cls(
            request_id=request_id,
            reason=reason,
            agent_id=caller.agent_id,
            session_id=caller.session_id,
        )
