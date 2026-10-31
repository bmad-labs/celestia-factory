from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class ReportStopFailureRequest:
    """A `StopFailure` input: the session whose turn failed, the failure, and the reset if given."""

    session_id: str
    error: str
    resets_at: Any = None

    @classmethod
    def from_hook_input(cls, hook_input: dict[str, Any]) -> ReportStopFailureRequest:
        session_id = hook_input.get("session_id")
        if not isinstance(session_id, str) or not session_id:
            raise FactoryError(ErrorCode.INPUT_INVALID, "StopFailure input has no session_id")
        error = hook_input.get("error")
        if not isinstance(error, str) or not error:
            raise FactoryError(ErrorCode.INPUT_INVALID, "StopFailure input has no error")
        return cls(session_id, error, hook_input.get("resets_at"))
