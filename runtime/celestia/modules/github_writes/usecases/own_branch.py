"""The worktree a GitHub write starts from, and the one branch it may move (AD-8, AD-23).

AD-8 gives every Agent its own worktree in the work clone: `<work>/<role>` for a shared Agent,
`<work>/lab-<n>/validator` for an App Validator, and `<work>/lab-<n>/story-<id>` for a Lab's Dev Agent. A
Lab keeps a parked Story's worktree beside the active one, so a Dev Agent's worktree is the one whose Story the
branch names. A Role without one of its own has no branch to push, so the write is refused like any other
owned branch.
"""

from collections.abc import Mapping
from pathlib import Path

from celestia.shared.domain.apis.git_api import GitApi
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.github_writes import own_branch
from celestia.shared.domain.rules.record_files import LAB_AGENT
from celestia.shared.domain.rules.setup_worktree import load_worktrees, recorded_setup_branch
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOT_OWN_BRANCH = "You push only your own branch from your own worktree; check the branch AD-8 gives you"


def own_worktree(
    git: GitApi,
    work: Path,
    agent_id: str,
    role: Role,
    branch: str,
    document: Mapping | None = None,
) -> Path | None:
    """The worktree of one Agent for this branch; None when it has none, or no single one matches the Story."""
    lab = LAB_AGENT.fullmatch(agent_id)
    if lab is None:
        return _repository(git, work / agent_id)
    number, member = lab.groups()
    lab_id = f"lab-{number}"
    if member == "validator":
        return _repository(git, work / lab_id / "validator")
    stories = sorted(path for path in (work / lab_id).glob("story-*") if _repository(git, path))
    matching = [
        path for path in stories if own_branch(role, path, branch, recorded_setup_branch(document, path))
    ]
    return matching[0] if len(matching) == 1 else None


def own_worktree_for_branch(
    git: GitApi,
    work: Path,
    agent_id: str,
    role: Role,
    branch: str,
    snapshots: SnapshotRepository | None = None,
) -> Path:
    """The caller's worktree, when `branch` is a branch of its Role and it exists there; `CF206` otherwise."""
    document, _, _ = load_worktrees(snapshots)
    worktree = own_worktree(git, work, agent_id, role, branch, document)
    if worktree is None or not own_branch(role, worktree, branch, recorded_setup_branch(document, worktree)):
        raise FactoryError(ErrorCode.BRANCH_NOT_OWN, NOT_OWN_BRANCH)
    if git.ref_sha(worktree, f"refs/heads/{branch}") is None:
        raise FactoryError(
            ErrorCode.BRANCH_NOT_OWN,
            f"The branch {branch} is not in your worktree; create it there with git switch -c {branch}",
        )
    return worktree


def _repository(git: GitApi, path: Path) -> Path | None:
    return path if git.is_repository(path) else None
