from collections.abc import Callable
from typing import Any

from celestia.modules.auth.auth_controller import AuthController
from celestia.modules.auth.usecases.login_coordinator import LoginCoordinator
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


def rpc_methods(controller: AuthController) -> dict[str, Callable[[Caller, dict[str, Any]], Response]]:
    return {
        "control.auth": controller.auth,
        "control.login": controller.login,
    }


def timer_entries(login: LoginCoordinator) -> dict[str, dict[str, Callable[[], object]]]:
    """Entries per runner timer, each named `<module>.<timer>`."""
    return {"tick": {"auth.expire-login": login.expire}}
