from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class WorktreeListPresenter:
    """`data` of `agent.worktree.list`: the Lab worktrees a shared Agent may read."""

    worktrees: list[dict[str, Any]]
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        return {"worktrees": self.worktrees}
