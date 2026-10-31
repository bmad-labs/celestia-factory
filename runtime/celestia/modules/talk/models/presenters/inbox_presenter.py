from dataclasses import dataclass
from typing import Any

from celestia.shared.domain.entities.record import Record

NOTHING_WAITING = "Nothing waiting"


@dataclass(frozen=True)
class InboxItem:
    """One unacked `inbox.item`, as `agent.inbox` answers it: a pointer, never the record's content."""

    id: str
    time: str
    item: str
    ref: str
    summary: str

    @classmethod
    def of(cls, record: Record) -> InboxItem:
        fields = record.fields
        return cls(
            record.id,
            record.time,
            str(fields.get("item", "")),
            str(fields.get("ref", "")),
            str(fields.get("summary", "")),
        )

    def to_data(self) -> dict[str, str]:
        return {
            "id": self.id,
            "time": self.time,
            "item": self.item,
            "ref": self.ref,
            "summary": self.summary,
        }


@dataclass(frozen=True)
class InboxPresenter:
    """`data` of an `agent.inbox` answer: what waited, now acked."""

    items: tuple[InboxItem, ...] = ()

    @property
    def message(self) -> str:
        return "Done" if self.items else NOTHING_WAITING

    def to_data(self) -> dict[str, Any]:
        return {"items": [item.to_data() for item in self.items]}
