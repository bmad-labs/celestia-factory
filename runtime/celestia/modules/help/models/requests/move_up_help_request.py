from dataclasses import dataclass
from typing import Any

from celestia.modules.help.models.requests.agent_call import bound_agent
from celestia.shared.domain.types.caller import Caller


@dataclass(frozen=True)
class MoveHelpUpRequest:
    """`agent.help-request.move-up`: the requester moves its own request up a step now (FR-34, D8)."""

    agent_id: str
    request_id: str
    help_id: str

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> MoveHelpUpRequest:
        return cls(
            agent_id=bound_agent(caller),
            request_id=str(params["request_id"]),
            help_id=str(params["help_id"]),
        )
