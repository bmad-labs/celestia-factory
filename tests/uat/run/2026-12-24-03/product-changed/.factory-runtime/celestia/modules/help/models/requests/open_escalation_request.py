from dataclasses import dataclass
from datetime import datetime
from typing import Any

from celestia.modules.help.models.requests.agent_call import bound_caller
from celestia.shared.domain.enums.escalation_kind import EscalationKind
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.escalation import EscalationAsk, deadline_after
from celestia.shared.domain.rules.user_message import raw_id_problem
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

# The fields every Agent ask carries beyond the FR-17 ones; the runner draws the shared layout from them.
LAYOUT_FIELDS = ("work", "steps", "current_step", "option_effects", "recommended_option")
# The User reads each of these as it is; `details` alone may hold an id.
USER_TEXTS = (
    "work",
    "question",
    "context",
    "steps",
    "options",
    "option_effects",
    "recommendation",
    "default",
)


@dataclass(frozen=True)
class OpenEscalationRequest:
    """`agent.escalation.open`: the FR-17 question the User reads, and the links that point at its work."""

    agent_id: str
    role: Role
    request_id: str
    escalation_kind: str
    question: str
    context: str
    options: tuple[str, ...]
    recommendation: str
    default: str
    default_safe: bool
    deadline_hours: int | None = None
    story_id: str | None = None
    pr: int | None = None
    sha: str | None = None
    help_id: str | None = None
    work: str | None = None
    steps: tuple[str, ...] = ()
    current_step: int | None = None
    option_effects: tuple[str, ...] = ()
    recommended_option: int | None = None
    details: str | None = None

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> OpenEscalationRequest:
        agent_id, role = bound_caller(caller)
        _check_layout(params)
        hours = params.get("deadline_hours")
        return cls(
            agent_id=agent_id,
            role=role,
            request_id=str(params["request_id"]),
            escalation_kind=str(params["escalation_kind"]),
            question=str(params["question"]),
            context=str(params["context"]),
            options=tuple(params["options"]),
            recommendation=str(params["recommendation"]),
            default=str(params["default"]),
            default_safe=bool(params["default_safe"]),
            deadline_hours=hours if isinstance(hours, int) else None,
            story_id=params.get("story_id"),
            pr=params.get("pr"),
            sha=params.get("sha"),
            help_id=params.get("help_id"),
            work=str(params["work"]),
            steps=tuple(params["steps"]),
            current_step=int(params["current_step"]),
            option_effects=tuple(params["option_effects"]),
            recommended_option=int(params["recommended_option"]),
            details=params.get("details"),
        )

    def ask(self, now: datetime) -> EscalationAsk:
        """The question the User reads, its deadline `deadline_hours` after `now` (24 h by default)."""
        return EscalationAsk(
            question=self.question,
            context=self.context,
            options=self.options,
            recommendation=self.recommendation,
            default=self.default,
            default_safe=self.default_safe,
            deadline=deadline_after(now, self.deadline_hours),
            work=self.work,
            steps=self.steps,
            current_step=self.current_step,
            option_effects=self.option_effects,
            recommended_option=self.recommended_option,
            details=self.details,
        )

    def links(self) -> dict[str, Any]:
        """The optional fields the record carries when the call names them."""
        return {
            "story_id": self.story_id,
            "pr": self.pr,
            "sha": self.sha,
            "help_id": self.help_id,
        }

    def facts(self) -> dict[str, Any]:
        """The ids `Technical details` shows, so an Agent can find the records behind the question."""
        return {
            "Asked by": self.agent_id,
            "Request": self.request_id,
            # The question must not name the grade, and this kind does.
            "Kind": None if self.escalation_kind == EscalationKind.SILVER_REVIEW else self.escalation_kind,
            "Story": self.story_id,
            "Pull request": self.pr,
            "Commit": self.sha,
            "Help Request": self.help_id,
        }


def _check_layout(params: dict[str, Any]) -> None:
    """`CF101` naming the field that is missing, out of range, or holds a raw record id."""
    for name in LAYOUT_FIELDS:
        if not params.get(name):
            raise _invalid(f"{name}: the User needs it to understand the question; add it")
    if len(params["option_effects"]) != len(params["options"]):
        raise _invalid("option_effects: give one effect for each option, in the same order")
    if not 1 <= params["current_step"] <= len(params["steps"]):
        raise _invalid("current_step: give the number of one of the steps, from 1")
    if not 1 <= params["recommended_option"] <= len(params["options"]):
        raise _invalid("recommended_option: give the number of one of the options, from 1")
    for name in USER_TEXTS:
        value = params[name]
        for text in (value,) if isinstance(value, str) else value:
            problem = raw_id_problem(text)
            if problem is not None:
                raise _invalid(f"{name}: {problem}")


def _invalid(message: str) -> FactoryError:
    return FactoryError(ErrorCode.INPUT_INVALID, message)
