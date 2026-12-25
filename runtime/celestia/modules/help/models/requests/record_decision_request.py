from dataclasses import dataclass
from typing import Any

from celestia.modules.github_writes.models.requests.agent_call import user_text
from celestia.modules.help.models.requests.agent_call import bound_caller
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller


@dataclass(frozen=True)
class RecordDecisionRequest:
    """`agent.decision.record`: the User's words, the question they answer, and where they said them."""

    agent_id: str
    role: Role
    request_id: str
    subject: str
    question: str
    user_words: str
    where: str
    escalation_id: str | None = None
    pr: int | None = None
    sha: str | None = None
    work_unit: str | None = None
    approves: bool | None = None
    post_on: str | None = None

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> RecordDecisionRequest:
        agent_id, role = bound_caller(caller)
        return cls(
            agent_id=agent_id,
            role=role,
            request_id=str(params["request_id"]),
            subject=str(params["subject"]),
            question=user_text(params, "question"),
            user_words=str(params["user_words"]),
            where=user_text(params, "where"),
            escalation_id=params.get("escalation_id"),
            pr=params.get("pr"),
            sha=params.get("sha"),
            work_unit=params.get("work_unit"),
            approves=params.get("approves"),
            post_on=params.get("post_on"),
        )

    def links(self) -> dict[str, Any]:
        """The optional fields the record carries when the call names them."""
        return {
            "escalation_id": self.escalation_id,
            "pr": self.pr,
            "sha": self.sha,
            "work_unit": self.work_unit,
            "approves": self.approves,
        }
