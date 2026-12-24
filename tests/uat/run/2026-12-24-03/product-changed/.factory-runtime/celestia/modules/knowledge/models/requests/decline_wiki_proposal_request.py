from dataclasses import dataclass
from typing import Any

from celestia.modules.knowledge.models.requests.agent_call import bound_caller
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller


@dataclass(frozen=True)
class DeclineWikiProposalRequest:
    """`agent.wiki.decline`: one open Wiki Proposal and why its lesson stays out (FR-22)."""

    agent_id: str
    role: Role
    request_id: str
    proposal_id: str
    reason: str

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> DeclineWikiProposalRequest:
        agent_id, role = bound_caller(caller)
        return cls(
            agent_id=agent_id,
            role=role,
            request_id=str(params["request_id"]),
            proposal_id=str(params["proposal_id"]),
            reason=str(params["reason"]),
        )
