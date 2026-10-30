import os
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath

from celestia.shared.files.repositories.factory_files import ARCHIVE_STAMP_FORMAT, fsync_directory

REJECTED_FOLDER = PurePosixPath(".factory/archive/rejected")


class RejectedChangeFileRepository:
    """Moves a stray file of the state worktree to `.factory/archive/rejected/<time>/<its path>`."""

    def __init__(self, state_worktree: Path) -> None:
        self._state_worktree = state_worktree

    def keep(self, path: str, now: datetime) -> str:
        kept = REJECTED_FOLDER / now.astimezone(UTC).strftime(ARCHIVE_STAMP_FORMAT) / path
        target = self._state_worktree / kept
        target.parent.mkdir(parents=True, exist_ok=True)
        os.rename(self._state_worktree / path, target)
        fsync_directory(target.parent)
        return str(kept)
