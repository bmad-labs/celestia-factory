from dataclasses import dataclass
from typing import Any

from celestia.shared.domain.enums.login_state import LoginState
from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class AuthPresenter:
    """`data` of `control.auth`: the login state, the auth method, and the URL while one waits."""

    state: LoginState
    method: str
    url: str | None = None
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        data: dict[str, Any] = {"state": str(self.state), "method": self.method}
        if self.url is not None:
            data["url"] = self.url
        return data
