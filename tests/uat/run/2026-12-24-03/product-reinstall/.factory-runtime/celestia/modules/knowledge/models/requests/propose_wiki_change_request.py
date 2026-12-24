from dataclasses import dataclass
from typing import Any

from celestia.modules.knowledge.models.requests.agent_call import bound_caller, refuse_holdout
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.wiki import evidence_problem, slug_problem
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class ProposeWikiChangeRequest:
    """`agent.wiki.propose`: new knowledge for the Factory Wiki, waiting for the Librarian (FR-22)."""

    agent_id: str
    role: Role
    request_id: str
    slug: str
    topic: str
    text: str
    evidence: tuple[str, ...] = ()

    @classmethod
    def from_params(
        cls, params: dict[str, Any], caller: Caller, holdouts: str = DEFAULT_LAYOUT.holdouts_folder
    ) -> ProposeWikiChangeRequest:
        agent_id, role = bound_caller(caller)
        slug = str(params["slug"])
        problem = slug_problem(slug)
        if problem is not None:
            raise FactoryError(ErrorCode.INPUT_INVALID, problem)
        evidence = tuple(str(ref) for ref in params.get("evidence") or ())
        text = str(params["text"])
        refuse_holdout(text, holdouts, evidence)
        problem = evidence_problem(evidence)
        if problem is not None:
            raise FactoryError(ErrorCode.INPUT_INVALID, problem)
        return cls(
            agent_id=agent_id,
            role=role,
            request_id=str(params["request_id"]),
            slug=slug,
            topic=str(params["topic"]),
            text=text,
            evidence=evidence,
        )
