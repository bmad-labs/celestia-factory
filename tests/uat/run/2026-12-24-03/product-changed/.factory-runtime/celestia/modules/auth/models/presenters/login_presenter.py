from dataclasses import dataclass
from typing import Any

from celestia.shared.domain.enums.login_state import LoginState
from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class LoginPresenter:
    """`data` of `control.login`: the state after the action, and the URL while one waits."""

    state: LoginState
    url: str | None = None
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        data: dict[str, Any] = {"state": str(self.state)}
        if self.url is not None:
            data["url"] = self.url
        return data
