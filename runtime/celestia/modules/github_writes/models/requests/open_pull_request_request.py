from dataclasses import dataclass
from typing import Any

from celestia.modules.github_writes.models.requests.agent_call import bound_caller
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

# The PR kinds whose PR names its Factory Story (AD-23).
STORY_ID_KINDS = frozenset({"story", "setup"})


@dataclass(frozen=True)
class OpenPullRequestRequest:
    """`agent.pr.open`: the PR kind picks the base (AD-23); the Agent never chooses it."""

    agent_id: str
    role: Role
    request_id: str
    kind: str
    branch: str
    title: str
    summary: str
    body: str
    story_id: str | None = None

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> OpenPullRequestRequest:
        call = bound_caller(caller)
        kind = str(params["kind"])
        story_id = params.get("story_id")
        # A Setup PR names its Story too: the runner writes that Story's `done` on the next sync (AD-23).
        if kind in STORY_ID_KINDS and not story_id:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"story_id: a `{kind}` PR names the Factory Story id; add it",
            )
        return cls(
            agent_id=call.agent_id,
            role=call.role,
            request_id=str(params["request_id"]),
            kind=kind,
            branch=str(params["branch"]),
            title=str(params["title"]),
            summary=str(params["summary"]),
            body=str(params["body"]),
            story_id=story_id,
        )
