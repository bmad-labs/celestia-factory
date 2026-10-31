from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class FinalSavePresenter:
    """`data` of `agent.final-save`: the runner knows the save is written (03-ingress-api)."""

    def to_data(self) -> dict[str, Any]:
        return {"acknowledged": True}
