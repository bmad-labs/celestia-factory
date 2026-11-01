from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class WikiPagePresenter:
    """`data` of `agent.wiki.write`: the page, relative to `.factory/`."""

    path: str
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        return {"path": self.path}
