from datetime import UTC, datetime

from celestia.shared.domain.types.session_verdict import EndReason


def pane_end_line(end_reason: EndReason, ended_at: datetime) -> str:
    """The last line of a pane kept after its session ended (RD-5)."""
    moment = ended_at.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
    return f"session ended {end_reason} at {moment}"
