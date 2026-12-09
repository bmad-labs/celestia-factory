"""`.factory/worktrees.json` as a Setup Story's branch record (AD-8, AD-23).

A setup Story branches from `main` on `setup/<slug>`, a name that carries no Story id, so its one branch
is the record that proves which Story owns it. Every reader takes one guarded read: an absent, unreadable
or malformed file answers no document, and the caller decides whether that is a refusal or a wait.
"""

import logging
from collections.abc import Mapping
from pathlib import Path

from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository

WORKTREES = "worktrees.json"
SETUP = "setup"

logger = logging.getLogger(__name__)


def load_worktrees(snapshots: SnapshotRepository | None) -> tuple[dict | None, bool, bool]:
    """The one read: `(document, readable, replaceable)`.

    `readable` is True for a document and for a file known to be absent. `replaceable` is True when a
    broken body may be replaced without losing entries (a malformed file), and False for an IO fault,
    whose entries are unknown and must not be overwritten.
    """
    if snapshots is None:
        return None, False, False
    try:
        document = snapshots.read(WORKTREES)
    except ValueError as error:
        logger.warning("%s holds no object and may be replaced: %r", WORKTREES, error)
        return None, False, True
    except OSError as error:
        logger.warning("%s did not read; a setup branch waits or is refused: %r", WORKTREES, error)
        return None, False, False
    if document is None:
        return None, True, True
    return (document, True, False) if isinstance(document, Mapping) else (None, False, True)


def worktree_entries(document: Mapping | None) -> tuple[Mapping, ...]:
    """Every entry of the `worktrees` field; a missing or malformed field answers an empty tuple."""
    if not isinstance(document, Mapping):
        return ()
    entries = document.get("worktrees", [])
    if not isinstance(entries, list):
        return ()
    return tuple(entry for entry in entries if isinstance(entry, Mapping))


def setup_branches(document: Mapping | None) -> dict[str, str]:
    """Every `kind: setup` entry's Story id and recorded branch; a malformed entry is skipped."""
    found: dict[str, str] = {}
    for entry in worktree_entries(document):
        if entry.get("kind") != SETUP:
            continue
        story_id, branch = entry.get("story_id"), entry.get("branch")
        if isinstance(story_id, str) and isinstance(branch, str) and branch.startswith(f"{SETUP}/"):
            found[story_id] = branch
    return found


def setup_pulls(document: Mapping | None) -> dict[str, int]:
    """Every `kind: setup` entry's Story id and the PR its Agent opened; a malformed entry is skipped."""
    found: dict[str, int] = {}
    for entry in worktree_entries(document):
        if entry.get("kind") != SETUP:
            continue
        story_id, pr = entry.get("story_id"), entry.get("pr")
        if isinstance(story_id, str) and isinstance(pr, int) and not isinstance(pr, bool):
            found[story_id] = pr
    return found


def recorded_setup_branch(document: Mapping | None, worktree: Path) -> str | None:
    """The `setup/<slug>` branch this worktree's `kind: setup` entry names, or None."""
    for entry in worktree_entries(document):
        if entry.get("kind") != SETUP or entry.get("path") != str(worktree):
            continue
        branch = entry.get("branch")
        return branch if isinstance(branch, str) else None
    return None


def recorded_worktree_branch(document: Mapping | None, worktree: Path) -> str | None:
    """The branch this worktree's entry records, whatever its kind, or None.

    `dispatch_story_usecase` writes the entry's branch before the Dev starts, and the refresh never
    changes it. That makes it the branch the Story was given, where the live checkout is only where the
    Dev happens to be: a Dev that switches to a side branch still has the recorded branch as its PR
    branch (R2-15-1).
    """
    for entry in worktree_entries(document):
        if entry.get("path") != str(worktree):
            continue
        branch = entry.get("branch")
        return branch if isinstance(branch, str) and branch else None
    return None


def mentions_story(subject: str, story_id: str) -> bool:
    """True when a commit subject starts with this Story id and a canonical separator.

    A PR title may start with the id and a colon (`4-2: title`) or the title itself may start with the id
    and a space (`4-2 title`), so both are the Story's. `4-20 …` is another Story.
    """
    return subject.startswith((f"{story_id}:", f"{story_id} "))
