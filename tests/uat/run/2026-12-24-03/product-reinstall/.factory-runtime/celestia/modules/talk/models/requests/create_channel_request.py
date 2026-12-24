from dataclasses import dataclass
from typing import Any

from celestia.modules.talk.models.requests.agent_call import bound_agent
from celestia.shared.domain.rules.channel import name_problem
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class CreateChannelRequest:
    """`agent.channel.create`: the caller opens a Channel and owns it (FR-19)."""

    agent_id: str
    request_id: str
    channel: str
    visibility: str
    members: tuple[str, ...]

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> CreateChannelRequest:
        agent_id = bound_agent(caller)
        channel = str(params["channel"])
        members = tuple(params["members"])
        problem = name_problem(channel, members) or _owner_problem(agent_id, members)
        if problem is not None:
            raise FactoryError(ErrorCode.INPUT_INVALID, problem)
        return cls(
            agent_id,
            str(params["request_id"]),
            channel,
            str(params["visibility"]),
            members,
        )

    def fields(self) -> dict[str, Any]:
        return {
            "channel": self.channel,
            "owner": self.agent_id,
            "visibility": self.visibility,
            "members": list(self.members),
        }


def _owner_problem(agent_id: str, members: tuple[str, ...]) -> str | None:
    """The owner reads every message and adds members, so it belongs to the Channel it opens."""
    if agent_id in members:
        return None
    return "members: the owner must be a member; add your own fixed id"
