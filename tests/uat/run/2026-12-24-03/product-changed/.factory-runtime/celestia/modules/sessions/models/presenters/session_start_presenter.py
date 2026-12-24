from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class SessionStartPresenter:
    """`data` of a `hook.session-start` answer: the decision the hook applies (03-ingress-api)."""

    decision: str
    reason: str | None = None

    @classmethod
    def allow(cls) -> SessionStartPresenter:
        return cls("allow")

    def to_data(self) -> dict[str, Any]:
        data: dict[str, Any] = {"decision": self.decision}
        if self.reason is not None:
            data["reason"] = self.reason
        return data
