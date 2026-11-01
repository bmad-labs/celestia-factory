from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class ContactsPresenter:
    """`data` of `agent.contacts.set`: the file it replaced, as the design names it."""

    path: str
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        return {"path": self.path}
