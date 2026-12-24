from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.user_message import raw_id_problem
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


def user_text(params: Mapping[str, Any], name: str) -> str:
    """One text the User reads on GitHub; `CF101` names the field when it holds a raw record id."""
    text = str(params[name])
    problem = raw_id_problem(text)
    if problem is not None:
        raise FactoryError(ErrorCode.INPUT_INVALID, f"{name}: {problem}")
    return text
