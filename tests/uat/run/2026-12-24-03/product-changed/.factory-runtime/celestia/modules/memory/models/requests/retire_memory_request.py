from dataclasses import dataclass
from typing import Any

from celestia.modules.memory.models.requests.agent_call import bound_agent
from celestia.shared.domain.types.caller import Caller


@dataclass(frozen=True)
class RetireMemoryRequest:
    """`agent.memory.retire`: one note of the caller's own Memory that no longer holds (FR-36)."""

    agent_id: str
    request_id: str
    retires: str
    reason: str

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> RetireMemoryRequest:
        return cls(
            agent_id=bound_agent(caller),
            request_id=str(params["request_id"]),
            retires=str(params["retires"]),
            reason=str(params["reason"]),
        )
