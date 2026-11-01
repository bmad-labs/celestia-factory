from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class PullRequestPresenter:
    """`data` of `agent.pr.open`: the PR, its URL and the base its kind chose."""

    pr: int
    url: str
    base: str
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        return {"pr": self.pr, "url": self.url, "base": self.base}
