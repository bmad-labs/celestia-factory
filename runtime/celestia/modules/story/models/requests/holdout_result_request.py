from dataclasses import dataclass
from typing import Any

from celestia.modules.github_writes.models.requests.agent_call import bound_caller
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

STORY_TARGET = "story"
STAGING_TARGET = "staging"
TARGETS = (STORY_TARGET, STAGING_TARGET)


@dataclass(frozen=True)
class HoldoutResultRequest:
    """`agent.holdout.result`: one proven fact on one SHA, by Scenario id or criterion id (AD-10)."""

    agent_id: str
    role: Role
    request_id: str
    target: str
    sha: str
    result: str
    scenario_id: str | None = None
    criterion: str | None = None
    story_id: str | None = None

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> HoldoutResultRequest:
        call = bound_caller(caller)
        target = _target(params.get("target"))
        story_id = _text(params.get("story_id"))
        if target == STORY_TARGET and story_id is None:
            raise FactoryError(ErrorCode.INPUT_INVALID, "story_id: a Story result names its Story")
        if target == STAGING_TARGET and story_id is not None:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                "story_id: a staging result names no Story; drop story_id or use `target: story`",
            )
        scenario_id = _text(params.get("scenario_id"))
        criterion = _text(params.get("criterion"))
        if (scenario_id is None) == (criterion is None):
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                "scenario_id and criterion: a result names exactly one of the two",
            )
        if target == STAGING_TARGET and criterion is not None:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                "criterion: a staging result names a Holdout Scenario, not a criterion",
            )
        return cls(
            agent_id=call.agent_id,
            role=call.role,
            request_id=_named(params, "request_id"),
            target=target,
            sha=_named(params, "sha"),
            result=_named(params, "result"),
            scenario_id=scenario_id,
            criterion=criterion,
            story_id=story_id,
        )


def _named(params: dict[str, Any], name: str) -> str:
    """A field the record cannot hold without; a missing one is bad input, not a crash."""
    value = params.get(name)
    if not isinstance(value, str) or not value:
        raise FactoryError(ErrorCode.INPUT_INVALID, f"{name}: a result names its {name}")
    return value


def _target(value: Any) -> str:
    """The run a result is about, which picks its file: a Story's run or `staging`."""
    if value not in TARGETS:
        raise FactoryError(ErrorCode.INPUT_INVALID, f"target: {value!r} is not story or staging")
    return value


def _text(value: Any) -> str | None:
    return value if isinstance(value, str) and value else None
