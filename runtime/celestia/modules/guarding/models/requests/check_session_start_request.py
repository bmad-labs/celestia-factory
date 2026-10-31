from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

SOURCES = ("startup", "resume", "clear", "compact")


@dataclass(frozen=True)
class CheckSessionStartRequest:
    """A `SessionStart` input, the launch marker of the process, and its inbox socket (AD-2, AD-12)."""

    session_id: str
    cwd: str
    source: str
    pid: int
    env_marker: str | None
    messaging_socket: str | None
    agent_id: str | None
    messaging_token: str | None

    @classmethod
    def from_hook_input(
        cls, hook_input: dict[str, Any], environment: dict[str, str], pid: int
    ) -> CheckSessionStartRequest:
        session_id = hook_input.get("session_id")
        if not isinstance(session_id, str) or not session_id:
            raise FactoryError(ErrorCode.INPUT_INVALID, "SessionStart input has no session_id")
        cwd = hook_input.get("cwd")
        if not isinstance(cwd, str) or not cwd:
            raise FactoryError(ErrorCode.INPUT_INVALID, "SessionStart input has no cwd")
        source = hook_input.get("source")
        if source not in SOURCES:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"SessionStart input has no known source: {source!r}")
        return cls(
            session_id,
            cwd,
            source,
            pid,
            environment.get("FACTORY_SETTINGS_MARKER"),
            _text(environment.get("CLAUDE_CODE_MESSAGING_SOCKET")),
            _text(environment.get("FACTORY_AGENT_ID")),
            _text(environment.get("CLAUDE_CODE_MESSAGING_TOKEN")),
        )


def _text(value: str | None) -> str | None:
    return value if value else None
