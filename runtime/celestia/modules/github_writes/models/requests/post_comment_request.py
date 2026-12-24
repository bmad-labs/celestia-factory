from dataclasses import dataclass
from typing import Any

from celestia.modules.github_writes.models.requests.agent_call import bound_caller, user_text
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class PostCommentRequest:
    """`agent.comment`: a PR or issue comment, or a reply in a review thread of a PR."""

    agent_id: str
    role: Role
    request_id: str
    target: str
    number: int
    text: str
    in_reply_to: int | None = None

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> PostCommentRequest:
        call = bound_caller(caller)
        in_reply_to = params.get("in_reply_to")
        target = str(params["target"])
        if in_reply_to is not None and target != "pr":
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                "in_reply_to: a review thread belongs to a PR; set target to pr or drop in_reply_to",
            )
        return cls(
            agent_id=call.agent_id,
            role=call.role,
            request_id=str(params["request_id"]),
            target=target,
            number=int(params["number"]),
            text=user_text(params, "text"),
            in_reply_to=in_reply_to,
        )
