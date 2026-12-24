from collections.abc import Callable
from typing import Any

from celestia.modules.reading.reading_controller import ReadingController
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


def rpc_methods(controller: ReadingController) -> dict[str, Callable[[Caller, dict[str, Any]], Response]]:
    return {
        "agent.records.tail": controller.records_tail,
        "agent.records.search": controller.records_search,
        "agent.records.show": controller.records_show,
        "agent.session-log": controller.session_log,
    }
