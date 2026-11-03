"""The one worktree a session can resume in (AD-8, Story 4.3).

A shared Agent runs in `work/<role>`, an App Validator in its Lab's `work/<lab>/validator`. A Dev Agent's
worktree is one Story's, and the registry does not hold it, so the tick cannot resume one: a dead Dev Agent
is ended and the reconcile dispatches a new session for the Story (AD-1).
"""

from pathlib import Path

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.record_files import lab_of

VALIDATOR_WORKTREE = "validator"


def session_worktree(work: Path, agent_id: str, role: Role) -> Path | None:
    """The folder a session of this Role resumes in; None when only a new session can bring it back."""
    if role is Role.DEV:
        return None
    if role is Role.VALIDATOR:
        return work / str(lab_of(agent_id)) / VALIDATOR_WORKTREE
    return work / str(role)
