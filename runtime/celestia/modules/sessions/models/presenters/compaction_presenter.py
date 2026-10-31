from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class CompactionPresenter:
    """`data` of a `hook.pre-compact` answer: the session's counts after this report (03-ingress-api)."""

    compactions: int
    compactions_unplanned: int

    def to_data(self) -> dict[str, Any]:
        return {"compactions": self.compactions, "compactions_unplanned": self.compactions_unplanned}
