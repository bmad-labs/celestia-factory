from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class BlueprintReviewPresenter:
    """`data` of `agent.blueprint.review`; a Story PR has no `grade` here, because its Story grade counts."""

    pr: int
    sha: str
    url: str
    grade: str | None = None
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        data: dict[str, Any] = {"pr": self.pr, "sha": self.sha, "url": self.url}
        if self.grade is not None:
            data["grade"] = self.grade
        return data
