from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class CommentPresenter:
    """`data` of `agent.comment`: the comment id and its URL."""

    comment_id: int
    url: str
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        return {"comment_id": self.comment_id, "url": self.url}
