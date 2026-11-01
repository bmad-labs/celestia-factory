from collections.abc import Iterable
from dataclasses import dataclass

from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class AgentCall:
    """The caller as the runner bound it at the socket: a fixed id and a Role (AD-2)."""

    agent_id: str
    role: Role


def bound_caller(caller: Caller) -> AgentCall:
    """The caller's fixed id and Role: a process outside every Factory session writes nothing (`CF207`)."""
    if caller.agent_id is None or caller.role is None:
        raise FactoryError(ErrorCode.SESSION_NOT_FACTORY)
    return AgentCall(caller.agent_id, caller.role)


def display_name_of(agent_id: str, sessions: Iterable[Session]) -> str:
    """The Agent's display name from its registry entry: the name its launch and its tmux window carry."""
    return next((session.display_name for session in sessions if session.agent_id == agent_id), agent_id)
