from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class HelpOpenedPresenter:
    """`data` of `agent.help-request.open`: where the request opened and who was asked."""

    help_id: str
    step: str
    helpers: tuple[str, ...]
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        return {"help_id": self.help_id, "step": self.step, "helpers": list(self.helpers)}
