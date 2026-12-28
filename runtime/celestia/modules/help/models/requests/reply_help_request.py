from dataclasses import dataclass
from typing import Any

from celestia.modules.help.models.requests.agent_call import bound_agent
from celestia.shared.domain.rules.help_ladder import WAIT
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class ReplyHelpRequest:
    """`agent.help-request.reply`: an answer, "working on it, N min", or "I cannot help" (FR-34)."""

    agent_id: str
    request_id: str
    help_id: str
    reply: str
    text: str
    wait_minutes: int | None = None

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> ReplyHelpRequest:
        agent_id = bound_agent(caller)
        reply = str(params["reply"])
        wait_minutes = params.get("wait_minutes")
        if reply == WAIT and wait_minutes is None:
            raise FactoryError(ErrorCode.INPUT_INVALID, "wait_minutes is required when reply is wait")
        return cls(
            agent_id=agent_id,
            request_id=str(params["request_id"]),
            help_id=str(params["help_id"]),
            reply=reply,
            text=str(params["text"]),
            wait_minutes=wait_minutes,
        )

    def fields(self) -> dict[str, Any]:
        fields: dict[str, Any] = {
            "help_id": self.help_id,
            "reply": self.reply,
            "text": self.text,
        }
        if self.wait_minutes is not None:
            fields["wait_minutes"] = self.wait_minutes
        return fields
