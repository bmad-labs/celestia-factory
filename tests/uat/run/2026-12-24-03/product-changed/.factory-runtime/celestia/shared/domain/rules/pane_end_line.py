from datetime import UTC, datetime

from celestia.shared.domain.types.session_verdict import EndReason

# The work of these sessions is finished and saved, and the Agent's next session has a new id, so no
# relaunch would find and replace the pane.
FINISHED_REASONS: frozenset[EndReason] = frozenset({"story-end", "epic-restart"})


def closes_pane(end_reason: EndReason) -> bool:
    """True when the pane closes at the session's end; any other end keeps it with its end line (RD-5)."""
    return end_reason in FINISHED_REASONS


def pane_end_line(end_reason: EndReason, ended_at: datetime) -> str:
    """The last line of a pane kept after its session ended (RD-5)."""
    moment = ended_at.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
    return f"session ended {end_reason} at {moment}"
