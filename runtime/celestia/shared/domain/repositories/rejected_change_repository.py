from datetime import datetime
from typing import Protocol


class RejectedChangeRepository(Protocol):
    """Keeps changes the runner did not write, in `.factory/archive/rejected/` (AD-5)."""

    def keep(self, path: str, now: datetime) -> str:
        """Move one file, relative to the state worktree, out of the way; return where it went."""
        ...
