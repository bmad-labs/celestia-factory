from collections.abc import Mapping
from typing import Any, Protocol


class SnapshotRepository(Protocol):
    """Whole-file `.factory/` snapshots (`control.json`, `budget.json`, …), replaced by their one owner."""

    def read(self, name: str) -> dict[str, Any] | None:
        """The current document, or None when it was never written."""
        ...

    def replace(self, name: str, document: Mapping[str, Any]) -> None:
        """Archive the old version, then write the new one in place without a half-written state."""
        ...
