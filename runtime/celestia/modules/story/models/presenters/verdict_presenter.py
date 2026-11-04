from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class VerdictPresenter:
    """`data` of `agent.review.verdict`: the verdict file and the review that carries the findings."""

    verdict_path: str
    review_url: str
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        return {"verdict_path": self.verdict_path, "review_url": self.review_url}
