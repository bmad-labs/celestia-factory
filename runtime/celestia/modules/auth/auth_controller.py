from typing import Any

from celestia.modules.auth.models.requests.login_request import LoginRequest
from celestia.modules.auth.usecases.login_coordinator import LoginCoordinator
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


class AuthController:
    """JSON-RPC `control.auth` and `control.login` (modules.md). The transport lets only the User through."""

    def __init__(self, login: LoginCoordinator) -> None:
        self._login = login

    def auth(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._login.read()
        return Response.ok(presenter.message, presenter.to_data())

    def login(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._login.execute(LoginRequest.from_params(params))
        return Response.ok(presenter.message, presenter.to_data())
