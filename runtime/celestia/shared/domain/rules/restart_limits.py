from datetime import datetime, timedelta

from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.types.session_verdict import EndReason

RUNTIME_UPDATE = "runtime-update"
SIGNAL_RESTART = "signal-restart"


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
