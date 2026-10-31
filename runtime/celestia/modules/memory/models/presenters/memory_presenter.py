from dataclasses import dataclass
from typing import Any

from celestia.shared.domain.entities.record import Record
from celestia.utils.error_codes import ErrorCode

NO_NOTES = "No notes"


@dataclass(frozen=True)
class MemoryPresenter:
    """`data` of `agent.memory.list`: the caller's active notes, newest first."""

    entries: tuple[Record, ...] = ()
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        return {
            "entries": [
                {
                    "id": note.id,
                    "topic": note.fields["topic"],
                    "text": note.fields["text"],
                    "time": note.time,
                }
                for note in self.entries
            ]
        }
