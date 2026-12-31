from collections.abc import Callable
from typing import Any

from celestia.modules.delivery.delivery_controller import DeliveryController
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


def rpc_methods(
    controller: DeliveryController,
) -> dict[str, Callable[[Caller, dict[str, Any]], Response]]:
    return {
        "agent.request": controller.agent_request,
        "agent.board.status": controller.agent_board_status,
        "agent.blueprint.review": controller.agent_blueprint_review,
        "hook.stop": controller.hook_stop,
    }


def timer_entries(controller: DeliveryController) -> dict[str, dict[str, Callable[[], None]]]:
    """Entries per runner timer, each named `<module>.<timer>`; the refresh runs first, then the result
    read, then the Setup-ready announce of a validated PR, then the reconcile, then the readiness grade
    of the fetched `staging` tip, then the Release report for every unit whose Stories that tip marks
    done, then the daily issue of the merged changes."""
    return {
        "loop": {
            "delivery.worktrees": controller.worktrees,
            "delivery.build-result": controller.build_result,
            "delivery.setup-ready": controller.setup_ready,
            "delivery.reconcile": controller.loop,
            "delivery.readiness": controller.readiness,
            "delivery.release": controller.release,
            "delivery.changes": controller.changes,
        }
    }
