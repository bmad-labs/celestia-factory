from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class ClockResponse:
    """`data` of a clock use case: the Agents it woke."""

    woken: tuple[str, ...] = ()

    def to_data(self) -> dict[str, Any]:
        return {"woken": list(self.woken)}
