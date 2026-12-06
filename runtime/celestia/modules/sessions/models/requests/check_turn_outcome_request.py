from dataclasses import dataclass
from typing import Any

from celestia.shared.domain.rules.user_question import cut_for_turn
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

MESSAGE_LIMIT = 20000


@dataclass(frozen=True)
class CheckTurnOutcomeRequest:
    """`hook.turn-check`: the turn that is ending, and the session the socket bound (`_api.json`).

    `agent_id` and `caller_session_id` come from the caller binding, never from the hook input, so one
    Agent cannot report another's turn.
    """

    session_id: str
    stop_hook_active: bool
    last_assistant_message: str
    background_tasks: int
    agent_id: str
    caller_session_id: str

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> CheckTurnOutcomeRequest:
        session_id = params.get("session_id")
        if not isinstance(session_id, str) or not session_id:
            raise FactoryError(
                ErrorCode.INPUT_INVALID, "hook.turn-check: session_id must be a non-empty string"
            )
        if caller.agent_id is None or caller.session_id is None:
            raise FactoryError(ErrorCode.SESSION_NOT_FACTORY, "Unknown session")
        message = params.get("last_assistant_message")
        return cls(
            session_id=session_id,
            stop_hook_active=params.get("stop_hook_active") is True,
            last_assistant_message=cut_for_turn(message, MESSAGE_LIMIT) if isinstance(message, str) else "",
            background_tasks=_background_count(params.get("background_tasks")),
            agent_id=caller.agent_id,
            caller_session_id=caller.session_id,
        )


def _background_count(value: object) -> int:
    """The hook input lists its background tasks; a caller may also send the count (`_api.json`)."""
    if isinstance(value, list):
        return len(value)
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value
    return 0
