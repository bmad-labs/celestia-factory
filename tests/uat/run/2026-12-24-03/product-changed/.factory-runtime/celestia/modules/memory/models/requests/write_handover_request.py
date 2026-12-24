from dataclasses import dataclass
from typing import Any

from celestia.modules.memory.models.requests.agent_call import bound_agent
from celestia.shared.domain.types.caller import Caller


@dataclass(frozen=True)
class WriteHandoverRequest:
    """`agent.handover.write`: one Handover Note or state checkpoint of the caller (FR-35, D23)."""

    agent_id: str
    request_id: str
    scope: str
    text: str
    work_unit: str | None = None
    story_id: str | None = None

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> WriteHandoverRequest:
        return cls(
            agent_id=bound_agent(caller),
            request_id=str(params["request_id"]),
            scope=str(params["scope"]),
            text=str(params["text"]),
            work_unit=params.get("work_unit"),
            story_id=params.get("story_id"),
        )
