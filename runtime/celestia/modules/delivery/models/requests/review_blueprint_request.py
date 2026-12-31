from dataclasses import dataclass
from typing import Any

from celestia.modules.github_writes.models.requests.agent_call import bound_caller, user_text
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.blueprint_review import CONFLICTS, BlueprintReview, diagram_problem
from celestia.shared.domain.rules.user_message import raw_id_problem
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

# The fields a problem of the whole text can come from.
REVIEW_TEXTS = "before, after, why or conflicts_with"


@dataclass(frozen=True)
class ReviewBlueprintRequest:
    """`agent.blueprint.review`: one PR SHA and what the Operations Director says about it (D34)."""

    agent_id: str
    role: Role
    request_id: str
    pr: int
    sha: str
    review: BlueprintReview

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> ReviewBlueprintRequest:
        call = bound_caller(caller)
        result = str(params["result"])
        conflicts_with = _words(params, "conflicts_with") if "conflicts_with" in params else None
        if (result == CONFLICTS) != (conflicts_with is not None):
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                "conflicts_with: name the part of the intent or the Decision Record with `conflicts`, and leave "
                "it out with `fits`",
            )
        diagram = user_text(params, "diagram").strip()
        problem = diagram_problem(diagram)
        if problem is not None:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"diagram: {problem}")
        review = BlueprintReview(
            result,
            _words(params, "before"),
            _words(params, "after"),
            _words(params, "why"),
            diagram,
            conflicts_with,
        )
        # A code fence at the start of one field hides an id from the check of that field alone, and it is no
        # fence behind the label it gets in the comment.
        problem = raw_id_problem(review.text)
        if problem is not None:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"{REVIEW_TEXTS}: {problem}")
        return cls(
            agent_id=call.agent_id,
            role=call.role,
            request_id=str(params["request_id"]),
            pr=int(params["pr"]),
            sha=str(params["sha"]),
            review=review,
        )


def _words(params: dict[str, Any], name: str) -> str:
    """One text for the User on one line, the form every reader shows, so the later checks read that form."""
    words = " ".join(user_text(params, name).split())
    if not words:
        raise FactoryError(ErrorCode.INPUT_INVALID, f"{name}: the text is empty")
    return words
