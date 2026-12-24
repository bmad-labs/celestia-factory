from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class TurnCheckResponse:
    """`hook.turn-check`'s answer: `block` with the reason the turn must go on, or nothing (`_api.json`)."""

    decision: str | None = None
    reason: str | None = None

    @classmethod
    def allow(cls) -> TurnCheckResponse:
        return cls()

    @classmethod
    def blocked(cls, reason: str) -> TurnCheckResponse:
        return cls("block", reason)

    def to_data(self) -> dict[str, Any]:
        return {} if self.decision is None else {"decision": self.decision, "reason": self.reason}
