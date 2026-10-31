from collections.abc import Callable
from typing import Any

from celestia.modules.sessions.sessions_controller import SessionsController
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


def rpc_methods(
    controller: SessionsController,
) -> dict[str, Callable[[Caller, dict[str, Any]], Response]]:
    return {"hook.session-start": controller.hook_session_start}


def timer_entries(controller: SessionsController) -> dict[str, dict[str, Callable[[], object]]]:
    """Entries per runner timer, each named `<module>.<timer>`."""
    return {"tick": {"sessions.refresh-status": controller.refresh_status}}
