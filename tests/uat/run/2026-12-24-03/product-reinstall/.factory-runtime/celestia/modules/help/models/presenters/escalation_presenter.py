from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class EscalationPresenter:
    """`data` of `agent.escalation.open`: the issue that asks the question, and its deadline."""

    escalation_id: str
    issue: int
    url: str
    deadline: str | None = None
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "escalation_id": self.escalation_id,
            "issue": self.issue,
            "url": self.url,
        }
        if self.deadline is not None:
            data["deadline"] = self.deadline
        return data
