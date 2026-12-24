import json
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from celestia.shared.domain.enums.role import Role
from celestia.shared.files.repositories.factory_files import replace_file
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class FileSettingsRepository:
    """Role templates in the runtime's `settings/`; rendered files in the Factory home, mode `0600`
    because each holds its session's launch marker (AD-2)."""

    def __init__(self, templates: Path, rendered: Path) -> None:
        self._templates = templates
        self._rendered = rendered

    def template(self, role: Role) -> str:
        try:
            return (self._templates / f"{role}.json").read_text(encoding="utf-8")
        except FileNotFoundError:
            raise FactoryError(ErrorCode.CONFIG_INVALID, f"settings/{role}.json is missing") from None

    def write(self, agent_id: str, settings: Mapping[str, Any]) -> Path:
        path = self._rendered / f"{agent_id}.json"
        replace_file(path, (json.dumps(settings, indent=2) + "\n").encode("utf-8"))
        return path
