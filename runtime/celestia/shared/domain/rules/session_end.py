"""The one `session.ended` key and field set: the tick's reader and the Dev Agent's final save share both.

The request id carries the session and its launch `marker`, so a second writer of the same launch finds
the first record and never writes another (AD-1). `final_save` says whether the Agent saved its work
before the end, not who observed it.
"""

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.types.session_verdict import END_REASONS, EndReason


def session_end_fields(entry: Session, reason: EndReason, final_save: bool) -> dict[str, object]:
    return {
        "agent_id": entry.agent_id,
        "session_id": entry.session_id,
        "end_reason": reason,
        "compactions": entry.compactions,
        "final_save": final_save,
    }


def session_end_request_id(entry: Session) -> str:
    return f"runner:session:{entry.session_id}:end:{entry.marker}"


def recorded_end_reason(record: Record) -> EndReason:
    """The record's own reason; a value outside `EndReason`, or none, reads `stop`."""
    reason = record.fields.get("end_reason")
    return reason if isinstance(reason, str) and reason in END_REASONS else "stop"
