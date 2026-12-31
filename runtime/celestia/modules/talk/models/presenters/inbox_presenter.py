from dataclasses import dataclass
from typing import Any

from celestia.shared.domain.entities.record import Record

NOTHING_WAITING = "Nothing waiting"


@dataclass(frozen=True)
class InboxItem:
    """One unacked `inbox.item`, as `agent.inbox` answers it: a pointer, and the User's own words.

    `text` is absent for every item kind but `user-reply`, `user-review` and `user-issue`: D10 makes the
    answer a pointer, and CAP-11 adds the words an Agent can act on without a second GitHub read.
    `detail` is the failing check's summary and tail on the Delivery Manager's item about a red check, and
    the waiting shared PRs on the `daily-review` item, because `summary` holds one line and cuts at 200.
    """

    id: str
    time: str
    item: str
    ref: str
    summary: str
    text: str | None = None
    detail: str | None = None

    @classmethod
    def of(cls, record: Record) -> InboxItem:
        fields = record.fields
        text = fields.get("text")
        detail = fields.get("detail")
        return cls(
            record.id,
            record.time,
            str(fields.get("item", "")),
            str(fields.get("ref", "")),
            str(fields.get("summary", "")),
            text if isinstance(text, str) and text else None,
            detail if isinstance(detail, str) and detail else None,
        )

    def to_data(self) -> dict[str, str]:
        data = {
            "id": self.id,
            "time": self.time,
            "item": self.item,
            "ref": self.ref,
            "summary": self.summary,
        }
        if self.text is not None:
            data["text"] = self.text
        if self.detail is not None:
            data["detail"] = self.detail
        return data


@dataclass(frozen=True)
class InboxPresenter:
    """`data` of an `agent.inbox` answer: what waited, now acked."""

    items: tuple[InboxItem, ...] = ()

    @property
    def message(self) -> str:
        return "Done" if self.items else NOTHING_WAITING

    def to_data(self) -> dict[str, Any]:
        return {"items": [item.to_data() for item in self.items]}
