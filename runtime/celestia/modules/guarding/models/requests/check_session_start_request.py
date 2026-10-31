from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class CheckSessionStartRequest:
    """A `SessionStart` input and the launch marker of the process that runs the hook."""

    session_id: str
    env_marker: str | None

    @classmethod
    def from_hook_input(
        cls, hook_input: dict[str, Any], environment: dict[str, str]
    ) -> CheckSessionStartRequest:
        session_id = hook_input.get("session_id")
        if not isinstance(session_id, str) or not session_id:
            raise FactoryError(ErrorCode.INPUT_INVALID, "SessionStart input has no session_id")
        return cls(session_id, environment.get("FACTORY_SETTINGS_MARKER"))
