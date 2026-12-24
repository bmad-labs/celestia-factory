from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class DoorbellRequest:
    """A `CwdChanged` or `FileChanged` input: only the session id names whose bell to read."""

    session_id: str

    @classmethod
    def from_hook_input(cls, hook_input: dict[str, Any]) -> DoorbellRequest:
        session_id = hook_input.get("session_id")
        if not isinstance(session_id, str) or not session_id:
            raise FactoryError(ErrorCode.INPUT_INVALID, "the hook input has no session_id")
        return cls(session_id)
