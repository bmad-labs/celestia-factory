from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class HelpMovedPresenter:
    """`data` of `agent.help-request.move-up`: the new step and the request that opened there."""

    moved_to: str
    next_help_id: str
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        return {"moved_to": self.moved_to, "next_help_id": self.next_help_id}
