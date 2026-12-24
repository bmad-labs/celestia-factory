from dataclasses import dataclass
from typing import Any

from celestia.modules.github_writes.models.requests.agent_call import bound_caller
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller


@dataclass(frozen=True)
class PushBranchRequest:
    """`agent.push`: the caller's own branch; the role decides which branch can be its own (AD-23)."""

    agent_id: str
    role: Role
    request_id: str
    branch: str

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> PushBranchRequest:
        call = bound_caller(caller)
        return cls(
            agent_id=call.agent_id,
            role=call.role,
            request_id=str(params["request_id"]),
            branch=str(params["branch"]),
        )
