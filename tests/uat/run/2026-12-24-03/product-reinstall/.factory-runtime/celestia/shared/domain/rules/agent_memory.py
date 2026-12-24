"""Agent Memory (FR-36): the notes an Agent still holds, and the rule its boot read answers.

A note is never deleted: `celestia memory retire` appends a `memory.retired` record that names it, and
the active set is every `memory.added` note that no such record names.
"""

from collections.abc import Iterable

from celestia.shared.domain.entities.record import Record

ADDED = "memory.added"
RETIRED = "memory.retired"


def active_notes(records: Iterable[Record]) -> list[Record]:
    """The `memory.added` notes a `memory.retired` has not named, newest first.

    `records` arrive oldest first, as the log does. A note with no `topic` or no `text` cannot be
    answered by the list's output schema, so it is skipped, the way a kind the reader does not know is.
    """
    log = list(records)
    retired = {record.fields.get("retires") for record in log if record.kind == RETIRED}
    return [
        record
        for record in reversed(log)
        if record.kind == ADDED and record.id not in retired and _listable(record)
    ]


def _listable(record: Record) -> bool:
    return isinstance(record.fields.get("topic"), str) and isinstance(record.fields.get("text"), str)
