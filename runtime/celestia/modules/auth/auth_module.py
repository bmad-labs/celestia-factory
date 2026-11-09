from collections.abc import Callable
from typing import Any

from celestia.modules.auth.auth_controller import AuthController
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


def rpc_methods(controller: AuthController) -> dict[str, Callable[[Caller, dict[str, Any]], Response]]:
    return {
        "control.auth": controller.auth,
        "control.login": controller.login,
    }
