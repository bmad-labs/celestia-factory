from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class HelpRepliedPresenter:
    """`data` of `agent.help-request.reply`: the id of the appended `help.replied` record."""

    record_id: str
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        return {"record_id": self.record_id}
