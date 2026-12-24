from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class SessionLogRequest:
    """`agent.session-log`: one Agent's sessions, cut to one Story or to one session (AD-5)."""

    agent_id: str
    session_id: str | None = None
    story_id: str | None = None

    @classmethod
    def from_params(cls, params: dict[str, Any]) -> SessionLogRequest:
        return cls(
            agent_id=str(params["agent_id"]),
            session_id=params.get("session_id"),
            story_id=params.get("story_id"),
        )
