from collections.abc import Callable
from typing import Any

from celestia.modules.observing.observing_controller import ObservingController
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


def rpc_methods(controller: ObservingController) -> dict[str, Callable[[Caller, dict[str, Any]], Response]]:
    return {
        "hook.alert": controller.hook_alert,
        "hook.message-sent": controller.hook_message_sent,
    }
