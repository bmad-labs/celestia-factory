from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class SetHoldRequest:
    """`control.hold`: one Agent's `hold` flag, its stuck prompt line, or both (AD-12, RD-2).

    `agent_id` is a fixed id or a display name (Story 1.14). `hold` is None when the call leaves the
    flag alone; `clear_draft` asks for the prompt line to be cleared and recorded. A call that names
    neither action is refused `CF302`.
    """

    agent_id: str
    hold: bool | None
    clear_draft: bool = False

    @classmethod
    def from_params(cls, params: dict[str, Any]) -> SetHoldRequest:
        unknown = sorted(set(params) - {"agent_id", "hold", "clear_draft"})
        if unknown:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"control.hold: unknown field {', '.join(unknown)}")
        agent_id = params.get("agent_id")
        if not isinstance(agent_id, str) or not agent_id:
            raise FactoryError(
                ErrorCode.INPUT_INVALID, "control.hold: agent_id must be a fixed id or a display name"
            )
        hold = params.get("hold")
        if "hold" in params and not isinstance(hold, bool):
            raise FactoryError(ErrorCode.INPUT_INVALID, "control.hold: hold must be true or false")
        clear_draft = params.get("clear_draft", False)
        if not isinstance(clear_draft, bool):
            raise FactoryError(ErrorCode.INPUT_INVALID, "control.hold: clear_draft must be true or false")
        if hold is None and not clear_draft:
            raise FactoryError(ErrorCode.STATE_MOVE_INVALID, "control.hold: give hold, clear_draft, or both")
        return cls(agent_id=agent_id, hold=hold, clear_draft=clear_draft)
