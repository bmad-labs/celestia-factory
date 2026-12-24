from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class HandleRateLimitRequest:
    """`hook.stop-failure`: the failure a turn ended with, and the reset when the hook names it."""

    session_id: str
    error: str
    resets_at: Any = None

    @classmethod
    def from_params(cls, params: dict[str, Any]) -> HandleRateLimitRequest:
        session_id = params.get("session_id")
        error = params.get("error")
        if not isinstance(session_id, str) or not session_id:
            raise FactoryError(ErrorCode.INPUT_INVALID, "hook.stop-failure: no session_id")
        if not isinstance(error, str) or not error:
            raise FactoryError(ErrorCode.INPUT_INVALID, "hook.stop-failure: no error")
        return cls(session_id, error, params.get("resets_at"))
