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


def load_worktrees(snapshots: SnapshotRepository | None) -> dict | None:
    """The one read: a missing, unreadable or malformed `worktrees.json` answers None and logs once."""
    if snapshots is None:
        return None
    try:
        document = snapshots.read(WORKTREES)
    except (OSError, ValueError) as error:
        logger.warning("%s did not read; a setup branch waits or is refused: %r", WORKTREES, error)
        return None
    return document if isinstance(document, Mapping) else None


def setup_branches(document: Mapping | None) -> dict[str, str]:
    """Every `kind: setup` entry's Story id and recorded branch; a malformed entry is skipped."""
    if not isinstance(document, Mapping):
        return {}
    found: dict[str, str] = {}
    for entry in document.get("worktrees", []):
        if not isinstance(entry, Mapping) or entry.get("kind") != SETUP:
            continue
        story_id, branch = entry.get("story_id"), entry.get("branch")
        if isinstance(story_id, str) and isinstance(branch, str) and branch.startswith(f"{SETUP}/"):
            found[story_id] = branch
    return found


def recorded_setup_branch(document: Mapping | None, worktree: Path) -> str | None:
    """The `setup/<slug>` branch this worktree's `kind: setup` entry names, or None."""
    if not isinstance(document, Mapping):
        return None
    for entry in document.get("worktrees", []):
        if not isinstance(entry, Mapping) or entry.get("kind") != SETUP:
            continue
        if entry.get("path") != str(worktree):
            continue
        branch = entry.get("branch")
        return branch if isinstance(branch, str) else None
    return None


def mentions_story(subject: str, story_id: str) -> bool:
    """True when a commit subject starts with this Story id and a canonical separator.

    A PR title may start with the id and a colon (`4-2: title`) or the title itself may start with the id
    and a space (`4-2 title`), so both are the Story's. `4-20 …` is another Story.
    """
    return subject.startswith((f"{story_id}:", f"{story_id} "))
