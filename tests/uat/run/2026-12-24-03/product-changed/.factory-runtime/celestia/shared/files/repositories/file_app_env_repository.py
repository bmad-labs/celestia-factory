from collections.abc import Mapping
from pathlib import Path

from celestia.shared.domain.rules.app_environment import app_env_text
from celestia.shared.files.repositories.factory_files import replace_file


class FileAppEnvRepository:
    """`secrets/app.env`: the app's secrets, mode `0600`, replaced whole so no stale key survives."""

    def __init__(self, path: Path) -> None:
        self._path = path

    def write(self, values: Mapping[str, str]) -> Path:
        replace_file(self._path, app_env_text(values).encode("utf-8"), 0o600)
        return self._path

    def clear(self) -> None:
        """Remove the file, so a Factory with no `app_env_keys` leaves no earlier secret behind."""
        self._path.unlink(missing_ok=True)
