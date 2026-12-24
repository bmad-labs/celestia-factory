from collections.abc import Callable
from typing import Any

from celestia.modules.control.control_controller import ControlController
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


def rpc_methods(controller: ControlController) -> dict[str, Callable[[Caller, dict[str, Any]], Response]]:
    return {
        "control.start": controller.start,
        "control.status": controller.status,
        "control.pause": controller.pause,
        "control.resume": controller.resume,
        "control.stop": controller.stop,
        "control.hold": controller.hold,
    }


def timer_entries(controller: ControlController) -> dict[str, dict[str, Callable[[], object]]]:
    """Entries per runner timer, each named `<module>.<timer>`."""
    return {
        "loop": {
            "control.watch-power": controller.watch_power,
            "control.deploy-runtime": controller.deploy_runtime,
        }
    }


# Read files only, so the transport may run them beside a long timer entry.
# `control.status` reads `control.json`, `budget.json`, the health list and `registry/sessions.json`
# too; the stop poll of `celestia stop` must never wait behind the tick that advances the stop.
READ_ONLY_METHODS = frozenset({"control.status"})
