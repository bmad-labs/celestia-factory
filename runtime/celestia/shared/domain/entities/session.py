from dataclasses import dataclass
from datetime import datetime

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
