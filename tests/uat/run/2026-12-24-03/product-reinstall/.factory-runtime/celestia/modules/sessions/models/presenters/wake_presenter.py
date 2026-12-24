from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class WakePresenter:
    """What one wake call did: the wake it touched, and the rung it sent (`None` when it sent none)."""

    agent_id: str
    wake_id: str | None = None
    step: str | None = None

    def to_data(self) -> dict[str, Any]:
        return {"agent_id": self.agent_id, "wake_id": self.wake_id, "step": self.step}
