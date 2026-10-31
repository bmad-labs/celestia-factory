"""D10: an inbox item waits until its owner acks it with `celestia inbox`."""

from collections.abc import Sequence

from celestia.shared.domain.entities.record import Record

ITEM = "inbox.item"
ACKED = "inbox.acked"


def inbox_log(agent_id: str) -> str:
    """`<agent-dir>/inbox.jsonl`: one Agent's items and acks (02-factory-records `inbox.item`)."""
    return f"agents/{agent_id}/inbox.jsonl"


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
