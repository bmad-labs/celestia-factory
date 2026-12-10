"""Whether a registry entry's session still runs (AD-1): one rule for the claim path and the reconcile.

Its `factory-exec` lock answers that, and a lock the probe cannot read counts as held so that no unknown
answer starts a second `claude`. A missing lock is read through the pid, and only a pid whose command line
names this session id is that session: a Mac may reuse a pid.
"""

from collections.abc import Iterable

from celestia.shared.domain.apis.process_api import ProcessApi
from celestia.shared.domain.apis.session_lock_api import SessionLockApi
from celestia.shared.domain.entities.session import Session


def is_live(session: Session, locks: SessionLockApi, process: ProcessApi) -> bool:
    """True when this session's process still runs."""
    try:
        if locks.is_held(session.session_id):
            return True
    except OSError:
        return True
    command = process.command_of(session.pid)
    return command is not None and f"--session-id {session.session_id}" in command


def live_lab_dev(
    sessions: Iterable[Session],
    agent_id: str,
    locks: SessionLockApi,
    process: ProcessApi,
) -> Session | None:
    """The live Dev Agent of this Lab, whatever Story it holds, or None.

    A Lab runs one Dev session, so a dispatch into a Lab whose Dev is still live would start a second
    session under the same name, and the launch would refuse it after the dispatch had already made a
    worktree. The caller refuses before any git step instead.
    """
    return next(
        (
            session
            for session in sessions
            if session.agent_id == agent_id and is_live(session, locks, process)
        ),
        None,
    )


def live_dev_session(
    sessions: Iterable[Session],
    story_id: str,
    agent_id: str,
    locks: SessionLockApi,
    process: ProcessApi,
) -> Session | None:
    """The live Dev Agent that holds this Story, or None: one session per Story (AD-1).

    The entry must name the Lab's Dev Agent id, so a live Validator or another Story's Dev Agent never
    answers for it. An entry with no `story_id` — written before the claim recorded one, or by an older
    runner — counts as live for every dispatch of its Lab: its session may hold the folder a dispatch
    would move, and no unknown answer may trash a worktree or start a second `claude`.
    """
    return next(
        (
            session
            for session in sessions
            if session.agent_id == agent_id
            and session.story_id in (None, story_id)
            and is_live(session, locks, process)
        ),
        None,
    )


def live_story_dev(
    sessions: Iterable[Session],
    story_id: str,
    agent_id: str,
    locks: SessionLockApi,
    process: ProcessApi,
) -> Session | None:
    """The live Dev Agent whose entry names this Story, or None.

    A read reasons about one Story, so an entry with no `story_id` is not its Dev: stopping that session
    would take the Lab's Dev off another Story. The dispatch guard keeps `live_dev_session`'s wider
    answer; only the read and its stop use this rule (R1-15-3).
    """
    return next(
        (
            session
            for session in sessions
            if session.agent_id == agent_id
            and session.story_id == story_id
            and is_live(session, locks, process)
        ),
        None,
    )
