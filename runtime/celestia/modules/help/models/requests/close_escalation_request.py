from dataclasses import dataclass
from typing import Any

from celestia.modules.github_writes.models.requests.agent_call import user_text
from celestia.modules.help.models.requests.agent_call import bound_caller
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller


@dataclass(frozen=True)
class CloseEscalationRequest:
    """`agent.escalation.open` with `close`: the Escalation the opener acted on, and what it did."""

    agent_id: str
    role: Role
    request_id: str
    escalation_id: str
    outcome: str

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> CloseEscalationRequest:
        agent_id, role = bound_caller(caller)
        return cls(
            agent_id=agent_id,
            role=role,
            request_id=str(params["request_id"]),
            escalation_id=str(params["close"]),
            outcome=user_text(params, "outcome"),
        )
