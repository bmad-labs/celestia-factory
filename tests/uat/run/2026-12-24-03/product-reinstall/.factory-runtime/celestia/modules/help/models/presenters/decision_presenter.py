from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class DecisionPresenter:
    """`data` of `agent.decision.record`: the record the Agent wrote, and the copy the User sees."""

    decision_id: str
    copy_url: str
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        return {"decision_id": self.decision_id, "copy_url": self.copy_url}
