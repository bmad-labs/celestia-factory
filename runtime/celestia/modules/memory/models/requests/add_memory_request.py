from dataclasses import dataclass
from typing import Any

from celestia.modules.memory.models.requests.agent_call import bound_agent
from celestia.shared.domain.types.caller import Caller


@dataclass(frozen=True)
class AddMemoryRequest:
    """`agent.memory.add`: one lasting note of the caller's own Agent Memory (FR-36)."""

    agent_id: str
    request_id: str
    topic: str
    text: str
    evidence: tuple[str, ...] = ()

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> AddMemoryRequest:
        return cls(
            agent_id=bound_agent(caller),
            request_id=str(params["request_id"]),
            topic=str(params["topic"]),
            text=str(params["text"]),
            evidence=tuple(params.get("evidence") or ()),
        )
