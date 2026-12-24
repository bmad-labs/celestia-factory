from dataclasses import dataclass
from typing import Any

from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class ConfirmFinalSaveRequest:
    """`agent.final-save`: the caller's own final save is written (AD-1, FR-36).

    `request_id` is the Agent's idempotency key; a cut call may be retried with the same one.
    """

    request_id: str
    agent_id: str
    # The caller's registered session, so a save names its own launch and never another with the same id.
    session_id: str | None = None

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> ConfirmFinalSaveRequest:
        request_id = params.get("request_id")
        if not isinstance(request_id, str) or not request_id:
            raise FactoryError(
                ErrorCode.INPUT_INVALID, "agent.final-save: request_id must be a non-empty string"
            )
        if caller.agent_id is None:
            raise FactoryError(ErrorCode.SESSION_NOT_FACTORY)
        return cls(request_id=request_id, agent_id=caller.agent_id, session_id=caller.session_id)
