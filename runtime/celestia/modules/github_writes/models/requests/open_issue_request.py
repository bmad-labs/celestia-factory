from dataclasses import dataclass
from typing import Any

from celestia.modules.github_writes.models.requests.agent_call import bound_caller, user_text
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller


@dataclass(frozen=True)
class OpenIssueRequest:
    """`agent.issue.open`: one issue, its labels, and the User as assignee only when asked (`github.md`)."""

    agent_id: str
    role: Role
    request_id: str
    title: str
    body: str
    labels: tuple[str, ...] = ()
    assign_user: bool = False

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> OpenIssueRequest:
        call = bound_caller(caller)
        return cls(
            agent_id=call.agent_id,
            role=call.role,
            request_id=str(params["request_id"]),
            title=user_text(params, "title"),
            body=user_text(params, "body"),
            labels=tuple(params.get("labels", ())),
            assign_user=bool(params.get("assign_user", False)),
        )
