from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class RunStatePresenter:
    """`data` of `agent.run.set`: the record the move wrote, and the two states it joins."""

    record_id: str
    from_state: str | None
    to_state: str
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        return {"record_id": self.record_id, "from": self.from_state, "to": self.to_state}
