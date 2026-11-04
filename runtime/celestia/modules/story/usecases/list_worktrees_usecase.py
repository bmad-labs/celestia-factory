from typing import Any

from celestia.modules.story.models.presenters.worktree_list_presenter import WorktreeListPresenter
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository

WORKTREES = "worktrees.json"
FIELDS = ("path", "owner", "lab_id", "story_id", "branch", "head", "dirty")
REQUIRED = ("path", "owner", "lab_id", "branch", "head", "dirty")


class ListWorktreesUseCase:
    """`agent.worktree.list`: every Lab worktree the runner recorded (AD-8, `modules.md:286`).

    The file is the runner's, so this use case only reads it. It answers an entry that carries a `lab_id`,
    because only a Lab worktree has the `owner` the contract requires; `work/staging` and the Role worktrees
    have none. Every field the contract requires is checked for its type, and an entry that fails a check is
    skipped, so one bad entry never hides the others or breaks the answer. `parked` is passed through when
    true, because the answer cannot derive it.

    The Role is not checked here: `may_call` refuses a Lab Agent with `CF201` before the handler lookup (D4).
    """

    def __init__(self, snapshots: SnapshotRepository) -> None:
        self._snapshots = snapshots

    def execute(self, lab_id: str | None = None) -> WorktreeListPresenter:
        document = self._snapshots.read(WORKTREES) or {}
        listed = [
            entry for entry in (_listed(other, lab_id) for other in document.get("worktrees", [])) if entry
        ]
        return WorktreeListPresenter(listed)


def _listed(entry: Any, lab_id: str | None) -> dict[str, Any] | None:
    """One entry shaped to the contract fields, or None when the answer cannot carry it.

    A field the entry does not hold is left out, so a validator entry carries no `story_id`. `parked` is
    answered only when it is true, because a running Story's entry carries none.
    """
    if not isinstance(entry, dict):
        return None
    if lab_id is not None and entry.get("lab_id") != lab_id:
        return None
    types = {"path": str, "owner": str, "lab_id": str, "branch": str, "head": str, "dirty": bool}
    if any(not isinstance(entry.get(key), types[key]) for key in REQUIRED):
        return None
    if entry.get("story_id") is not None and not isinstance(entry["story_id"], str):
        return None
    if entry.get("parked") is not None and not isinstance(entry["parked"], bool):
        return None
    listed = {key: entry[key] for key in FIELDS if entry.get(key) is not None}
    if entry.get("parked") is True:
        listed["parked"] = True
    return listed
