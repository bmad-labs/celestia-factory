from dataclasses import dataclass

from celestia.shared.domain.enums.role import Role


@dataclass(frozen=True)
class Session:
    """One live Agent session in `registry/sessions.json`. `pid` is its `claude` process, the anchor of caller binding."""

    agent_id: str
    role: Role
    session_id: str
    pid: int
