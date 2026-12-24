from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode

ACCEPTED = "accepted"


@dataclass(frozen=True)
class RequestPresenter:
    """`data` of `agent.request`: the request record, and the outcome once the runner has one.

    The answer is `accepted` even when the action was refused: the DM asked, the runner took the request,
    and the refusal travels as `request.refused` and in its inbox (AD-16).
    """

    request_record_id: str
    state: str
    outcome: str | None = None
    code: str | None = None
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        data: dict[str, Any] = {"request_record_id": self.request_record_id, "state": self.state}
        if self.outcome is not None:
            data["outcome"] = self.outcome
        if self.code is not None:
            data["code"] = self.code
        return data
