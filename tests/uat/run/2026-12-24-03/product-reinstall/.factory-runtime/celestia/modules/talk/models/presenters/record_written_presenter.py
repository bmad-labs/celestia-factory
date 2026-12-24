from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class RecordWrittenPresenter:
    """`data` of a use case that appended one record: its id, so the caller can point at it."""

    id: str

    def to_data(self) -> dict[str, Any]:
        return {"id": self.id}
