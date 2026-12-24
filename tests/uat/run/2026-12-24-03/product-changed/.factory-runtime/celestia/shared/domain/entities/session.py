from dataclasses import dataclass
from datetime import datetime

from celestia.shared.domain.entities.config import Profile
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus


@dataclass(frozen=True)
class Session:
    """One Agent session in `registry/sessions.json`. `pid` is its `claude` process, the anchor of caller binding."""

    agent_id: str
    role: Role
    session_id: str
    pid: int
    display_name: str
    window_id: str
    marker: str
    runtime_sha: str
    started_at: datetime
    status: SessionStatus
    compactions: int
    compactions_unplanned: int
    # Saved by the `SessionStart` report; None until then, and after a resume until the new report.
    messaging_socket: str | None = None
    # The token the inbox socket asks for before a message; the same report saves it (Story 1.18 measured
    # that 2.1.308 drops a line sent without it).
    messaging_token: str | None = None
    # The Profile this session launched with: a change in `config/` applies at the next launch (AD-1).
    profile: Profile | None = None
    # The Story a Dev Agent session builds; None for every shared Role and App Validator (AD-1, AD-8).
    story_id: str | None = None
    # Set from a `holdout-read` guard alert: this transcript holds holdout text, so no Role but the App
    # Validator resumes it (AD-10).
    holdout_read: bool = False
    # The last allowed `Stop`; None reads as `started_at` (AD-26).
    last_stop_at: datetime | None = None
    # The newest outcome the transport marked for this session (RD-14).
    last_outcome_at: datetime | None = None
    # Blocks of the current turn, counted by the runner (RD-15); `/clear` restarts them, `compact` does not.
    turn_blocks: int = 0
