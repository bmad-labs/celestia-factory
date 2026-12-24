from datetime import datetime, timedelta

from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.health_digest import BLOCKED_SESSION, DEAF_SESSION
from celestia.shared.domain.types.session_verdict import EndReason

RUNTIME_UPDATE = "runtime-update"
SIGNAL_RESTART = "signal-restart"


def stuck_cause(entry: Session, deaf_agents: frozenset[str]) -> str | None:
    """Why one session cannot act, or None when it can: a pane prompt, or an unproven wake while idle.

    `deaf_agents` holds the ids with an open `deaf-session` problem; the digest writes that key and the
    restart use case reads it (D31).
    """
    if entry.status is SessionStatus.IDLE and entry.agent_id in deaf_agents:
        return DEAF_SESSION
    if entry.status in (SessionStatus.BLOCKED, SessionStatus.WAITING):
        return BLOCKED_SESSION
    return None


def stuck_due(onset: datetime, now: datetime, minutes: int) -> bool:
    """True when the stuck state has lasted `minutes`: the restart waits that long between attempts."""
    return now - onset >= timedelta(minutes=minutes)


def restart_reason(entry: Session, deployed_sha: str, rss_mb: int | None, now: datetime) -> EndReason | None:
    """Why one registry entry restarts at its next safe point, or None when it stays (AD-1).

    The deploy comes first: a session on an older runtime starts the merged one whatever its Profile says.
    Then the three Profile limits, and the Profile is the one the session launched with, never the file on
    disk. A limit is reached at its value, so `max_compactions = 2` restarts at the second compaction. A
    session with no Profile is a pre-1.17 entry: it restarts on the deploy alone, since nothing says which
    limits it launched with; an RSS reading that did not answer skips the RSS check.
    """
    if entry.runtime_sha != deployed_sha:
        return RUNTIME_UPDATE
    profile = entry.profile
    if profile is None:
        return None
    if entry.compactions >= profile.max_compactions:
        return SIGNAL_RESTART
    if rss_mb is not None and rss_mb >= profile.max_rss_mb:
        return SIGNAL_RESTART
    if profile.max_age_hours is not None and now - entry.started_at >= timedelta(hours=profile.max_age_hours):
        return SIGNAL_RESTART
    return None
