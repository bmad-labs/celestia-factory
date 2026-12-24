from celestia.shared.domain.rules.record_files import record_field
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


def caller_agent(caller: Caller) -> str:
    """The bound Agent: a process outside every Factory session owns no file (`CF207`)."""
    if caller.agent_id is None:
        raise FactoryError(ErrorCode.SESSION_NOT_FACTORY)
    return caller.agent_id


def no_file(name: str) -> str:
    """The `CF102` message: an unknown name, or the field this name's file still needs."""
    field = record_field(name)
    if field is None:
        return f"{name}: no record file has that name"
    return f"{name}: no record file without {field}; give {field} and call again"
