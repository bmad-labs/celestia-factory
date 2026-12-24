from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ReconcileResponse:
    """`data` of one loop's reconcile: the Stories it dispatched again."""

    dispatched: tuple[str, ...] = ()

    def to_data(self) -> dict[str, Any]:
        return {"dispatched": list(self.dispatched)}
