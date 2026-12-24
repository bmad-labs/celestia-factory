from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class ChannelWrittenPresenter:
    """`data` of a Channel write: the id of the header or member line it appended."""

    record_id: str
    message: str = ErrorCode.OK.message

    def to_data(self) -> dict[str, Any]:
        return {"record_id": self.record_id}
