from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class RunStatePresenter:
    """`data` of `agent.run.set`: the record the move wrote, and the two states it joins.

    `review_packet` is the `reviewing` move's extra field: the CI results and the Holdout Scenario results
    at that SHA, which the Review Lead cannot read itself (AD-14, AD-21). Every other move leaves it out,
    so their answers keep their published shape.
    """

    record_id: str
    from_state: str | None
    to_state: str
    review_packet: str | None = None
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        data: dict[str, Any] = {
            "record_id": self.record_id,
            "from": self.from_state,
            "to": self.to_state,
        }
        if self.review_packet is not None:
            data["review_packet"] = self.review_packet
        return data
