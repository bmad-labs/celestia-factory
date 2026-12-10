from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class DispatchPresenter:
    """`data` of one dispatch: the Story, the folder it builds in, and whether a session started.

    `dispatched` is False when the Story's spec is `done`: the folder and the session are then left alone,
    because a paid follow-up run is what AD-6 refuses.
    """

    story_id: str
    dispatched: bool
    path: str | None = None
    branch: str | None = None
    message: str = ErrorCode.OK.message
    # The holder's name when a live Dev session refused the dispatch; the runner parks the claim.
    refused: str | None = None

    def to_data(self) -> dict[str, Any]:
        data: dict[str, Any] = {"story_id": self.story_id, "dispatched": self.dispatched}
        if self.path is not None:
            data["path"] = self.path
        if self.branch is not None:
            data["branch"] = self.branch
        return data
