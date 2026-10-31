from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class PostInboxItemRequest:
    """One `inbox.item` to append for `to`, written by `sender` under `request_id` (D10).

    The item points to `ref`; it never copies the record's content. The first production sender is the
    pause notice; Channel posts arrive with the Channel commands.
    """

    sender: str
    request_id: str
    to: str
    item: str
    ref: str
    summary: str

    def fields(self) -> dict[str, Any]:
        return {"to": self.to, "item": self.item, "ref": self.ref, "summary": self.summary}
