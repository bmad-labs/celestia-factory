from collections.abc import Callable
from typing import Any

from celestia.modules.memory.memory_controller import MemoryController
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


def rpc_methods(controller: MemoryController) -> dict[str, Callable[[Caller, dict[str, Any]], Response]]:
    return {
        "agent.diary.add": controller.diary_add,
        "agent.memory.add": controller.memory_add,
        "agent.memory.list": controller.memory_list,
        "agent.memory.retire": controller.memory_retire,
        "agent.handover.write": controller.handover_write,
    }
