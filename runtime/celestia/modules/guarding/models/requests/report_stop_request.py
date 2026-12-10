from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.user_question import cut_for_turn
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

MESSAGE_LIMIT = 20000


@dataclass(frozen=True)
class ReportStopRequest:
    """A `Stop` input: the session whose turn ended, the Role its launch named, and the turn's last text."""

    session_id: str
    role: str | None
    stop_hook_active: bool = False
    last_assistant_message: str = ""
    background_tasks: int = 0

    @property
    def is_dev(self) -> bool:
        """True for the one Role whose allowed stop also reads its build result (`hooks.md:35`)."""
        return self.role == Role.DEV.value

    def turn_check_params(self) -> dict[str, Any]:
        """What `hook.turn-check` names beside the caller binding (`_api.json`)."""
        return {
            "session_id": self.session_id,
            "stop_hook_active": self.stop_hook_active,
            "last_assistant_message": self.last_assistant_message,
            "background_tasks": self.background_tasks,
        }

    @classmethod
    def from_hook_input(cls, hook_input: dict[str, Any], environment: Mapping[str, str]) -> ReportStopRequest:
        session_id = hook_input.get("session_id")
        if not isinstance(session_id, str) or not session_id:
            raise FactoryError(ErrorCode.INPUT_INVALID, "Stop input has no session_id")
        message = hook_input.get("last_assistant_message")
        return cls(
            session_id=session_id,
            role=environment.get("FACTORY_ROLE"),
            stop_hook_active=hook_input.get("stop_hook_active") is True,
            last_assistant_message=cut_for_turn(message, MESSAGE_LIMIT) if isinstance(message, str) else "",
            background_tasks=_background_count(hook_input.get("background_tasks")),
        )


def _background_count(value: object) -> int:
    """Claude Code lists the background tasks of the turn; an absent or odd value counts none."""
    if isinstance(value, list):
        return len(value)
    if isinstance(value, int) and not isinstance(value, bool) and value > 0:
        return value
    return 0
