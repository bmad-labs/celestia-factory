from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class MeterResponse:
    """`data` of a meter pass: the day's spend, the guard on, the Agents told and the resume, if any."""

    spent_usd: float = 0.0
    guard: str = "normal"
    noticed: tuple[str, ...] = ()
    resumed: bool = False

    def to_data(self) -> dict[str, Any]:
        return {
            "spent_usd": self.spent_usd,
            "guard": self.guard,
            "noticed": list(self.noticed),
            "resumed": self.resumed,
        }
