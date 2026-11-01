from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class IssuePresenter:
    """`data` of `agent.issue.open`: the issue number and its URL."""

    issue: int
    url: str
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        return {"issue": self.issue, "url": self.url}
