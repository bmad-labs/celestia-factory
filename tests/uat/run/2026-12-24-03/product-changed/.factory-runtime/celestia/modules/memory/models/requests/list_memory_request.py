from dataclasses import dataclass

from celestia.modules.memory.models.requests.agent_call import bound_agent
from celestia.shared.domain.types.caller import Caller


@dataclass(frozen=True)
class ListMemoryRequest:
    """`agent.memory.list` takes no field: it answers the caller's own active notes (FR-36)."""

    agent_id: str

    @classmethod
    def of(cls, caller: Caller) -> ListMemoryRequest:
        return cls(bound_agent(caller))
