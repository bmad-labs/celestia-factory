from collections.abc import Callable
from typing import Any

from celestia.modules.control.control_controller import ControlController
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


def rpc_methods(controller: ControlController) -> dict[str, Callable[[Caller, dict[str, Any]], Response]]:
    return {"control.start": controller.start, "control.status": controller.status}


def timer_entries(controller: ControlController) -> dict[str, dict[str, Callable[[], object]]]:
    """Entries per runner timer, each named `<module>.<timer>`."""
    return {"loop": {"control.watch-power": controller.watch_power}}


# Read files only, so the transport may run them beside a long timer entry.
READ_ONLY_METHODS = frozenset({"control.status"})
