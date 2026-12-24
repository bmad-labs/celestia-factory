from collections.abc import Mapping
from pathlib import Path
from typing import Any, Protocol

from celestia.shared.domain.enums.role import Role


class SettingsRepository(Protocol):
    """`--settings` files: Role templates in the runtime, one rendered file per Agent."""

    def template(self, role: Role) -> str: ...

    def write(self, agent_id: str, settings: Mapping[str, Any]) -> Path:
        """Replace the Agent's rendered settings file and return its path."""
        ...
