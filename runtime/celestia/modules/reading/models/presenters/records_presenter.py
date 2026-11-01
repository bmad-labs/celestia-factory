from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from celestia.shared.domain.entities.record import Record

DONE = "Done"
NO_MATCH = "No match"
NO_RECORDS = "No records"


@dataclass(frozen=True)
class RecordsPresenter:
    """`data` of an `agent.records.*` answer: a page of records, one record, or one snapshot file."""

    message: str = DONE
    records: tuple[Record, ...] = ()
    record: Record | None = None
    path: str | None = None
    text: str | None = None

    @classmethod
    def of_records(cls, records: Iterable[Record], message: str = DONE) -> RecordsPresenter:
        return cls(message=message, records=tuple(records))

    @classmethod
    def of_record(cls, record: Record) -> RecordsPresenter:
        return cls(record=record)

    @classmethod
    def of_snapshot(cls, path: str, text: str, message: str = DONE) -> RecordsPresenter:
        return cls(message=message, path=path, text=text)

    def to_data(self) -> dict[str, Any]:
        if self.path is not None:
            return {"path": self.path, "text": self.text}
        if self.record is not None:
            return {"record": self.record.to_dict()}
        return {"records": [record.to_dict() for record in self.records]}
