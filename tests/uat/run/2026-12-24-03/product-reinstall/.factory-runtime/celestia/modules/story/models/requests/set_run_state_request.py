from dataclasses import dataclass
from typing import Any

from celestia.modules.github_writes.models.requests.agent_call import bound_caller
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class SetRunStateRequest:
    """`agent.run.set`: one move the caller asks for, with the fields the canon move needs."""

    agent_id: str
    role: Role
    request_id: str
    story_id: str
    to: RunState
    lab_id: str | None = None
    pr: int | None = None
    sha: str | None = None
    reason: str | None = None

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> SetRunStateRequest:
        call = bound_caller(caller)
        pr = params.get("pr")
        if pr is not None and (not isinstance(pr, int) or isinstance(pr, bool)):
            raise FactoryError(ErrorCode.INPUT_INVALID, f"pr: {pr!r} is not a pull request number")
        return cls(
            agent_id=call.agent_id,
            role=call.role,
            request_id=_named(params, "request_id"),
            story_id=_named(params, "story_id"),
            to=_state(params.get("to")),
            lab_id=_text(params.get("lab_id")),
            pr=pr,
            sha=_text(params.get("sha")),
            reason=_text(params.get("reason")),
        )


def _named(params: dict[str, Any], name: str) -> str:
    """A field the move cannot run without; a missing one is bad input, not a crash."""
    value = params.get(name)
    if not isinstance(value, str) or not value:
        raise FactoryError(ErrorCode.INPUT_INVALID, f"{name}: a move names its {name}")
    return value


def _state(value: Any) -> RunState:
    try:
        return RunState(value)
    except ValueError:
        raise FactoryError(ErrorCode.INPUT_INVALID, f"to: {value!r} is not a Story run state") from None


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None
