from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

MESSAGE_TOOL = "SendMessage"
REPORT_FIELDS = ("session_id", "to", "text")


@dataclass(frozen=True)
class ReportMessageSentRequest:
    """One delivered `SendMessage`, as the `PostToolUse` hook reads it (hooks.md, FR-19)."""

    session_id: str
    to: str
    text: str

    @classmethod
    def from_hook_input(cls, hook_input: dict[str, Any]) -> ReportMessageSentRequest | None:
        """The message this call sent, or None when the tool was not `SendMessage` (every tool is seen)."""
        if hook_input.get("tool_name") != MESSAGE_TOOL:
            return None
        tool_input = hook_input.get("tool_input")
        given = tool_input if isinstance(tool_input, dict) else {}
        fields = {
            "session_id": hook_input.get("session_id"),
            "to": given.get("to"),
            "text": given.get("message"),
        }
        missing = [name for name in REPORT_FIELDS if not isinstance(fields[name], str) or not fields[name]]
        if missing:
            raise FactoryError(
                ErrorCode.INPUT_INVALID,
                f"PostToolUse {MESSAGE_TOOL} input has no {', '.join(missing)}",
            )
        return cls(**fields)
