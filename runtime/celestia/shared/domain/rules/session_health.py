from collections.abc import Sequence
from datetime import datetime, timedelta

from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.types.agent_status import AgentStatus
from celestia.shared.domain.types.session_verdict import EndReason, SessionVerdict
from celestia.shared.domain.types.tmux_window_state import TmuxWindowState

# `waiting` is a permission prompt: the runner marks the Agent `blocked` and never wakes it (AD-12).
WAITING = "waiting"
# The `claude agents --json` statuses a registry entry takes as they are.
AGENT_STATUSES = frozenset({"idle", "busy"})


def verdict_for(
    entry: Session,
    agents: Sequence[AgentStatus],
    windows: Sequence[TmuxWindowState],
    crashes: int,
) -> SessionVerdict:
    """Decide what one tick does with one registry entry.

    `crashes` counts the early-crash retries the runner already spent on the entry; at one, a later end is
    recorded but never resumed (04-egress-api/claude-cli.md). Only a live session clears that budget.
    """
    agent = _live_agent(entry.pid, agents)
    if agent is not None:
        # A live pid wins over a missing window: a `claude` that outlived its tab is left alone.
        return SessionVerdict("live", status=_status(agent.status, entry.status))
    end_reason = _end_reason(entry.window_id, windows)
    if end_reason is None:
        # The window still runs the process: `claude agents` has not caught up yet.
        return SessionVerdict("keep")
    if crashes > 0:
        return SessionVerdict("keep", end_reason=end_reason)
    return SessionVerdict(end_reason, end_reason=end_reason)


def is_early_crash(started_at: datetime, now: datetime, window: timedelta) -> bool:
    """True when the process ended within `window` of its start, so the resume counts against one retry.

    Exactly `window` counts as early: the launch budget of `control.start` treats 10 s the same way.
    """
    return now - started_at <= window


def _live_agent(pid: int, agents: Sequence[AgentStatus]) -> AgentStatus | None:
    """The `claude agents --json` entry of `pid`: a session is matched by pid, never by name."""
    return next((agent for agent in agents if agent.is_live and agent.pid == pid), None)


def _status(status: str | None, kept: SessionStatus) -> SessionStatus:
    """The registry status of a live Agent: `waiting` becomes `blocked`, an unknown status keeps the old one."""
    if status == WAITING:
        return SessionStatus.BLOCKED
    if status in AGENT_STATUSES:
        return SessionStatus(status)
    return kept


def _end_reason(window_id: str, windows: Sequence[TmuxWindowState]) -> EndReason | None:
    """Why the session ended, or None while its window still runs the process."""
    window = next((window for window in windows if window.window_id == window_id), None)
    if window is None:
        return "window-closed"
    return "crash" if window.pane_dead else None
