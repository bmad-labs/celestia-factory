from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from celestia.shared.domain.enums.role import Role
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@dataclass(frozen=True)
class ReportStopRequest:
    """A `Stop` input: the session whose turn ended, and the Role its launch named (AD-9)."""

    session_id: str
    role: str | None

    @property
    def is_dev(self) -> bool:
        """True for the one Role the event reports for: a Dev Agent's turn end (`hooks.md:35`)."""
        return self.role == Role.DEV.value

    @classmethod
    def from_hook_input(cls, hook_input: dict[str, Any], environment: Mapping[str, str]) -> ReportStopRequest:
        session_id = hook_input.get("session_id")
        if not isinstance(session_id, str) or not session_id:
            raise FactoryError(ErrorCode.INPUT_INVALID, "Stop input has no session_id")
        return cls(session_id, environment.get("FACTORY_ROLE"))
