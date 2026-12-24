from collections.abc import Mapping
from typing import Any, Protocol

from celestia.shared.domain.entities.record import Record


class RecordRepository(Protocol):
    """Append-only `.factory/` logs. Paths are relative to `.factory/`.

    A refusal raises `FactoryError`: `CF101` invalid record or path, `CF104` request id reused with
    other fields, `CF301` file lock not taken in time (safe to retry with the same request id).
    """

    def append(self, path: str, record: Record) -> Record:
        """Write one record; on a same-field repeat of its request id, return the first record instead."""
        ...

    def tail(self, path: str, count: int) -> list[Record]:
        """The last `count` records, oldest first, across the file and its rolled-over archives."""
        ...

    def records(self, path: str) -> list[Record]:
        """Every record of the file, oldest first, across its rolled-over archives."""
        ...

    def append_history(self, path: str, fields: Mapping[str, Any]) -> None:
        """Append one plain history line under `.factory/archive/`; history has no kind and no schema."""
        ...

    def log_paths(self, pattern: str) -> tuple[str, ...]:
        """Every live log and every archived copy a glob names, relative to `.factory/`."""
        ...

    def find_by_request_id(self, path: str, request_id: str) -> Record | None: ...
