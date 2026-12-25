from dataclasses import dataclass
from typing import Any

from celestia.modules.github_writes.models.requests.agent_call import bound_caller, user_text
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class ClosePullRequestRequest:
    """`agent.pr.close`: one PR the caller ends without a merge, and why.

    `replaced_by` is the PR that now carries the work.
    """

    agent_id: str
    role: Role
    request_id: str
    number: int
    reason: str
    replaced_by: int | None = None

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> ClosePullRequestRequest:
        call = bound_caller(caller)
        number = int(params["number"])
        replaced_by = params.get("replaced_by")
        if replaced_by == number:
            raise FactoryError(ErrorCode.INPUT_INVALID, "replaced_by: a pull request cannot replace itself")
        return cls(
            agent_id=call.agent_id,
            role=call.role,
            request_id=str(params["request_id"]),
            number=number,
            reason=user_text(params, "reason"),
            replaced_by=replaced_by,
        )
