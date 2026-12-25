from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class ClosedPullRequestPresenter:
    """`data` of `agent.pr.close`: the PR that is closed now."""

    number: int
    url: str
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        return {"pr": self.number, "url": self.url}
