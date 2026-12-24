from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class ChannelPostPresenter:
    """`data` of `agent.channel.post`: the message id and the Agents it was delivered to."""

    record_id: str
    delivered_to: tuple[str, ...]
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        return {"record_id": self.record_id, "delivered_to": list(self.delivered_to)}
