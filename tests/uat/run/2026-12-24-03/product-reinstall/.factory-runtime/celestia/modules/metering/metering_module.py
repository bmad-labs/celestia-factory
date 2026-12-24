from collections.abc import Callable
from typing import Any

from celestia.modules.metering.metering_controller import MeteringController
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


def rpc_methods(controller: MeteringController) -> dict[str, Callable[[Caller, dict[str, Any]], Response]]:
    return {"hook.stop-failure": controller.stop_failure}


def timer_entries(controller: MeteringController) -> dict[str, dict[str, Callable[[], object]]]:
    """Entries per runner timer, each named `<module>.<timer>`."""
    return {"tick": {"metering.tick": controller.tick}}
