from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class SetHoldRequest:
    """`control.hold`: one Agent's `hold` flag. `agent_id` is a fixed id or a display name (Story 1.14)."""

    agent_id: str
    hold: bool

    @classmethod
    def from_params(cls, params: dict[str, Any]) -> SetHoldRequest:
        unknown = sorted(set(params) - {"agent_id", "hold"})
        if unknown:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"control.hold: unknown field {', '.join(unknown)}")
        agent_id = params.get("agent_id")
        if not isinstance(agent_id, str) or not agent_id:
            raise FactoryError(
                ErrorCode.INPUT_INVALID, "control.hold: agent_id must be a fixed id or a display name"
            )
        hold = params.get("hold")
        if not isinstance(hold, bool):
            raise FactoryError(ErrorCode.INPUT_INVALID, "control.hold: hold must be true or false")
        return cls(agent_id=agent_id, hold=hold)
