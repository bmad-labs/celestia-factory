from dataclasses import dataclass

from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class ReadInboxRequest:
    """The caller of `agent.inbox`, bound by the socket; the request itself carries no field.

    `session_id` is the caller's own session, when its process tree names one, and it decides whether a
    shutdown notice belongs to this run of the session (AD-1, RD-4).
    """

    agent_id: str
    session_id: str | None = None

    @classmethod
    def of(cls, caller: Caller) -> ReadInboxRequest:
        """The bound Agent; a process outside every Factory session has no inbox (CF207)."""
        if caller.agent_id is None:
            raise FactoryError(ErrorCode.SESSION_NOT_FACTORY)
        return cls(caller.agent_id, caller.session_id)
