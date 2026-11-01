from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


def bound_agent(caller: Caller) -> str:
    """The caller's fixed id: a process outside every Factory session writes nothing (`CF207`)."""
    if caller.agent_id is None:
        raise FactoryError(ErrorCode.SESSION_NOT_FACTORY)
    return caller.agent_id


def bound_caller(caller: Caller) -> tuple[str, Role]:
    """The caller's fixed id and Role: a process outside every Factory session writes nothing (`CF207`)."""
    if caller.agent_id is None or caller.role is None:
        raise FactoryError(ErrorCode.SESSION_NOT_FACTORY)
    return caller.agent_id, caller.role
