from dataclasses import dataclass
from typing import Any

from celestia.modules.help.models.requests.agent_call import bound_agent
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

LOOKED_EMPTY = "looked needs at least one place: look before asking (FR-15)"


@dataclass(frozen=True)
class OpenHelpRequest:
    """`agent.help-request.open`: the five fields a Help Request needs, and an optional Story (FR-15, FR-34)."""

    agent_id: str
    request_id: str
    blocked: str
    tried: str
    looked: tuple[str, ...]
    options: tuple[str, ...]
    recommendation: str
    story_id: str | None = None

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> OpenHelpRequest:
        looked = tuple(params["looked"])
        if not looked:
            raise FactoryError(ErrorCode.INPUT_INVALID, LOOKED_EMPTY)
        return cls(
            agent_id=bound_agent(caller),
            request_id=str(params["request_id"]),
            blocked=str(params["blocked"]),
            tried=str(params["tried"]),
            looked=looked,
            options=tuple(params["options"]),
            recommendation=str(params["recommendation"]),
            story_id=params.get("story_id"),
        )

    def fields(self) -> dict[str, Any]:
        """The kind fields of the `help.opened` record, without the step and its helpers."""
        fields: dict[str, Any] = {
            "blocked": self.blocked,
            "tried": self.tried,
            "looked": list(self.looked),
            "options": list(self.options),
            "recommendation": self.recommendation,
        }
        if self.story_id is not None:
            fields["story_id"] = self.story_id
        return fields
