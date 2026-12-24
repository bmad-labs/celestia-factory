from dataclasses import dataclass
from typing import Any

from celestia.modules.talk.models.requests.agent_call import bound_agent
from celestia.shared.domain.types.caller import Caller


@dataclass(frozen=True)
class SetContactsRequest:
    """`agent.contacts.set`: the Delivery Manager replaces whom each Agent may message (AD-3)."""

    agent_id: str
    request_id: str
    contacts: dict[str, tuple[str, ...]]

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> SetContactsRequest:
        contacts = {
            str(agent): tuple(str(member) for member in members)
            for agent, members in params["contacts"].items()
        }
        return cls(bound_agent(caller), str(params["request_id"]), contacts)
