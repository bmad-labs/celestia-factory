from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

ACTIONS = ("start", "code", "status", "cancel")


@dataclass(frozen=True)
class LoginRequest:
    """`control.login`: one action on the pending login (FR-39, AD-25)."""

    action: str
    code: str | None = None

    @classmethod
    def from_params(cls, params: dict[str, Any]) -> LoginRequest:
        action = params.get("action")
        if action not in ACTIONS:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"action: {action!r} is not a login action; use one of {', '.join(ACTIONS)}",
            )
        code = params.get("code")
        if code is not None and not isinstance(code, str):
            raise FactoryError(ErrorCode.INPUT_INVALID, "code: the pasted code is text")
        if action == "code" and not code:
            raise FactoryError(
                ErrorCode.INPUT_INVALID, "code: action `code` carries the code the login page showed"
            )
        return cls(action, code or None)
