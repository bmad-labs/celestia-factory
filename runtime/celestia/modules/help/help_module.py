from collections.abc import Callable
from typing import Any

from celestia.modules.help.help_controller import HelpController
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


def rpc_methods(
    controller: HelpController,
) -> dict[str, Callable[[Caller, dict[str, Any]], Response]]:
    return {
        "agent.help-request.open": controller.agent_help_request_open,
        "agent.help-request.reply": controller.agent_help_request_reply,
        "agent.help-request.move-up": controller.agent_help_request_move_up,
        "agent.escalation.open": controller.agent_escalation_open,
        "agent.decision.record": controller.agent_decision_record,
    }
