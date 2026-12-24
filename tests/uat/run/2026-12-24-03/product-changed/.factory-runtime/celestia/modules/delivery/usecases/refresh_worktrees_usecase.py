import logging
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.utils.factory_error import FactoryError

WORKTREES = "worktrees.json"
LABS_LOG = "labs.jsonl"
LAB_DESTROYED = "lab.destroyed"
HEAD = "HEAD"

logger = logging.getLogger(__name__)


class RefreshWorktreesUseCase:
    """AD-8's `.factory/worktrees.json`, kept true by the runner on every loop and on a Lab create.

    `execute` drops an entry whose folder holds no `.git`, because that worktree is gone, and an entry whose
    Lab is closed, because a refused launch records the entry and then closes the Lab. It recomputes `head`
    and `dirty` for the rest. A git that refuses says nothing about the worktree, so its entry keeps the last
    values and the next loop retries. `replace` archives the old file, so a pass that changed no entry writes
    nothing: `updated_at` stays the time of the last real change.

    `record` upserts one entry by `path`, for a writer that already holds the values, such as the App
    Validator's worktree at Lab create.
    """

    def __init__(
        self,
        git: GitApi,
        snapshots: SnapshotRepository,
        records: RecordRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._git = git
        self._snapshots = snapshots
        self._records = records
        self._now = now

    def execute(self) -> None:
        """One refresh of every entry; nothing is written when the worktrees did not change."""
        document = self._snapshots.read(WORKTREES)
        if document is None:
            return
        entries = document.get("worktrees", [])
        closed = _closed_labs(self._records)
        refreshed = [
            entry
            for entry in (_refreshed(self._git, other, closed) for other in entries)
            if entry is not None
        ]
        if refreshed == entries:
            return
        self._write(refreshed)

    def record(self, entry: Mapping[str, Any]) -> None:
        """One entry, merged into the entry of the same path so a caller may omit a field."""
        document = self._snapshots.read(WORKTREES) or {}
        worktrees = [dict(other) for other in document.get("worktrees", [])]
        for index, other in enumerate(worktrees):
            if other.get("path") == entry.get("path"):
                worktrees[index] = {**other, **entry}
                break
        else:
            worktrees.append(dict(entry))
        self._write(worktrees)

    def _write(self, worktrees: list[dict[str, Any]]) -> None:
        self._snapshots.replace(
            WORKTREES,
            {
                "updated_at": self._now().strftime("%Y-%m-%dT%H:%M:%SZ"),
                "worktrees": worktrees,
            },
        )


def _closed_labs(records: RecordRepository) -> set[str]:
    """The Lab ids whose latest `lab.*` record is `lab.destroyed`."""
    latest: dict[str, str] = {}
    for record in records.records(LABS_LOG):
        if record.kind.startswith("lab.") and isinstance(record.fields.get("lab_id"), str):
            latest[record.fields["lab_id"]] = record.kind
    return {lab_id for lab_id, kind in latest.items() if kind == LAB_DESTROYED}


def _refreshed(git: GitApi, entry: dict[str, Any], closed: set[str]) -> dict[str, Any] | None:
    """This entry with its `HEAD` and its uncommitted state read again; None when it is gone.

    A folder without `.git` is a removed worktree, and an entry whose Lab is closed outlives its launch. A
    git that fails keeps the entry as it was, because a read that says nothing must not hide live work.
    """
    if entry.get("lab_id") in closed:
        return None
    worktree = Path(str(entry.get("path", "")))
    if not (worktree / ".git").exists():
        return None
    try:
        head = git.ref_sha(worktree, HEAD)
        dirty = bool(git.status(worktree))
    except (FactoryError, OSError) as error:
        logger.warning("%s: git did not read (%r); the entry keeps its last values", worktree, error)
        return entry
    if head is None:
        return entry
    return {**entry, "head": head, "dirty": dirty}
