from dataclasses import dataclass
from datetime import datetime
from typing import Any

from celestia.modules.help.models.requests.agent_call import bound_caller
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.escalation import EscalationAsk, deadline_after
from celestia.shared.domain.types.caller import Caller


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
    issue: int | None = None

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> OpenEscalationRequest:
        agent_id, role = bound_caller(caller)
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
        )

    def ask(self, now: datetime) -> EscalationAsk:
        """The question the issue shows, its deadline `deadline_hours` after `now` (24 h by default)."""
        return EscalationAsk(
            question=self.question,
            context=self.context,
            options=self.options,
            recommendation=self.recommendation,
            default=self.default,
            default_safe=self.default_safe,
            deadline=deadline_after(now, self.deadline_hours),
        )

    def links(self) -> dict[str, Any]:
        """The optional fields the record carries when the call names them."""
        return {
            "story_id": self.story_id,
            "pr": self.pr,
            "sha": self.sha,
            "help_id": self.help_id,
        }
