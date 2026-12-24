from dataclasses import dataclass


@dataclass(frozen=True)
class FileChange:
    """One changed path in a worktree, relative to its root, as `git status` reports it."""

    path: str
    tracked: bool
    deleted: bool
