from collections.abc import Iterable, Sequence

from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.types.caller import Caller


def bind_caller(chain: Sequence[int], sessions: Iterable[Session]) -> Caller | None:
    """The caller of a runner call: the nearest registered session in the peer's process chain, else the User.

    `chain` is the peer pid first, then its parents (AD-2). An empty chain means the peer exited before
    it was bound: None, so a process cannot pass as the User by exiting early.
    """
    if not chain:
        return None
    by_pid = {session.pid: session for session in sessions}
    for pid in chain:
        session = by_pid.get(pid)
        if session is not None:
            return Caller(session.agent_id, session.role, session.session_id)
    return Caller()
