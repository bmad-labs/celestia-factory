from dataclasses import dataclass
from typing import Any

from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

TRIGGERS = ("manual", "auto")


@dataclass(frozen=True)
class CountCompactionRequest:
    """`hook.pre-compact`: the session whose context compacted, and the trigger Claude Code reported.

    The Agent comes from the socket's bound caller, never from the hook input (AD-2).
    """

    agent_id: str
    trigger: str

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> CountCompactionRequest:
        trigger = params.get("trigger")
        if trigger not in TRIGGERS:
            raise FactoryError(
                ErrorCode.INPUT_INVALID, "hook.pre-compact: trigger must be `manual` or `auto`"
            )
        if caller.agent_id is None:
            raise FactoryError(ErrorCode.SESSION_NOT_FACTORY)
        return cls(agent_id=caller.agent_id, trigger=trigger)
