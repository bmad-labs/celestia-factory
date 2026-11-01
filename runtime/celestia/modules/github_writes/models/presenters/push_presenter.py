from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class PushPresenter:
    """`data` of `agent.push`: the branch that moved and the commit GitHub now holds."""

    branch: str
    sha: str
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        return {"branch": self.branch, "sha": self.sha}
