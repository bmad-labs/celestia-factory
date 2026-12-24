from dataclasses import dataclass
from typing import Any

from celestia.modules.talk.models.requests.agent_call import bound_agent
from celestia.shared.domain.types.caller import Caller


@dataclass(frozen=True)
class AddChannelMemberRequest:
    """`agent.channel.add-member`: the owner adds an Agent, or an Agent joins a public Channel (FR-19)."""

    agent_id: str
    request_id: str
    channel: str
    member: str

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> AddChannelMemberRequest:
        return cls(
            bound_agent(caller),
            str(params["request_id"]),
            str(params["channel"]),
            str(params["member"]),
        )

    def fields(self) -> dict[str, Any]:
        return {"channel": self.channel, "member": self.member}
