from collections.abc import Sequence
from datetime import datetime

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.record_files import agent_dir

ITEM = "inbox.item"
ACKED = "inbox.acked"
NOTICE = "notice"
RUNNER = "runner"
SUMMARY_LIMIT = 200


def summary(text: str) -> str:
    """One line for an inbox item: whitespace collapsed, cut to the schema's 200 characters."""
    return " ".join(text.split())[:SUMMARY_LIMIT]


def inbox_log(agent_id: str) -> str:
    """`<agent-dir>/inbox.jsonl`: one Agent's items and acks (02-factory-records `inbox.item`, D25)."""
    return f"{agent_dir(agent_id)}/inbox.jsonl"


def notice(agent_id: str, request_id: str, ref: str, summary: str, now: datetime) -> Record:
    """One `notice` item: it points at what changed, and never copies it (D10)."""
    fields = {"to": agent_id, "item": NOTICE, "ref": ref, "summary": summary}
    return Record.create(RUNNER, ITEM, request_id, fields, now)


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
