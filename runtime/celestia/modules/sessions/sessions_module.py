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
    """Entries per runner timer, each named `<module>.<timer>`.

    The sleep entry runs first: it writes the `runner.sleep` record, then the refresh below is the
    recovery pass that checks every `claude` pid and resumes the sessions that died (AD-12).
    """
    return {
        "tick": {
            "sessions.recover-after-sleep": controller.recover_after_sleep,
            "sessions.refresh-status": controller.refresh_status,
        }
    }
