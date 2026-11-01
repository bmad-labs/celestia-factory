from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

REPORT_FIELDS = ("session_id", "to", "text")


@dataclass(frozen=True)
class RecordSentMessageRequest:
    """One delivered `SendMessage` as its hook reported it (hook.message-sent, AD-3).

    The sender is absent on purpose: the runner binds it from the caller's process tree.
    """

    session_id: str
    to: str
    text: str

    @classmethod
    def from_params(cls, params: dict[str, Any]) -> RecordSentMessageRequest:
        missing = [
            name for name in REPORT_FIELDS if not isinstance(params.get(name), str) or not params[name]
        ]
        if missing:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"hook.message-sent: missing {', '.join(missing)}")
        return cls(**{name: params[name] for name in REPORT_FIELDS})
