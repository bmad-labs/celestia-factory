from collections.abc import Sequence
from datetime import datetime

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.record_files import agent_dir

ITEM = "inbox.item"
ACKED = "inbox.acked"
NOTICE = "notice"
STARTED = "session.started"
RUNNER = "runner"
SUMMARY_LIMIT = 200


def summary(text: str) -> str:
    """One line for an inbox item: whitespace collapsed, cut to the schema's 200 characters."""
    return " ".join(text.split())[:SUMMARY_LIMIT]


def inbox_log(agent_id: str) -> str:
    """`<agent-dir>/inbox.jsonl`: one Agent's items and acks (02-factory-records `inbox.item`, D25)."""
    return f"{agent_dir(agent_id)}/inbox.jsonl"


def notice(
    agent_id: str,
    request_id: str,
    ref: str,
    summary: str,
    now: datetime,
    session_id: str | None = None,
) -> Record:
    """One `notice` item: it points at what changed, and never copies it (D10).

    A shutdown notice names the session it was written for, so a resumed session can tell that notice
    from its own (AD-1, RD-4). A pause or a budget notice stops no process and names none.
    """
    fields = {"to": agent_id, "item": NOTICE, "ref": ref, "summary": summary}
    if session_id is not None:
        fields["session_id"] = session_id
    return Record.create(RUNNER, ITEM, request_id, fields, now)


def latest_session_start(records: Sequence[Record], session_id: str) -> datetime | None:
    """The newest `session.started` time of this session id, or None when the log holds none.

    A resumed session keeps its id and writes one more `session.started`, so the newest record is the
    cutoff for every notice written before this run (AD-1, RD-4).
    """
    moments = [
        moment
        for record in records
        if record.kind == STARTED
        and record.fields.get("session_id") == session_id
        and (moment := _moment(record.time)) is not None
    ]
    return max(moments, default=None)


def is_stale_shutdown(record: Record, session_id: str, latest_start: datetime) -> bool:
    """True when a shutdown notice belongs to an earlier run of the session, so it is acked unseen.

    A notice that names no session is kept: it was written before a session id was carried, and hiding
    it could hide the real stop. A notice for another session id is stale whatever its time, because a
    resumed session keeps its own id (AD-1, RD-4).
    """
    if record.kind != ITEM or record.fields.get("item") != NOTICE:
        return False
    noticed_for = record.fields.get("session_id")
    if not isinstance(noticed_for, str) or not noticed_for:
        return False
    if noticed_for != session_id:
        return True
    moment = _moment(record.time)
    return moment is not None and moment < latest_start


def _moment(value: str) -> datetime | None:
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def unacked(records: Sequence[Record]) -> list[Record]:
    """The `inbox.item` records no `inbox.acked` record names, oldest first.

    Both kinds live in one log per Agent, so the whole file tells what still waits; records of any
    other kind are ignored.
    """
    acked = {
        item_id
        for record in records
        if record.kind == ACKED
        for item_id in record.fields.get("items", ())
        if isinstance(item_id, str)
    }
    return [record for record in records if record.kind == ITEM and record.id not in acked]
