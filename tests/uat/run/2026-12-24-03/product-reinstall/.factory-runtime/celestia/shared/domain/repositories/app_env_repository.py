from collections.abc import Mapping
from pathlib import Path
from typing import Protocol


class AppEnvRepository(Protocol):
    """`secrets/app.env`: the app's secrets, readable by the owner only, for the App Validator to source."""

    def write(self, values: Mapping[str, str]) -> Path:
        """Replace the file whole, mode `0600`, and return its path."""
        ...

    def clear(self) -> None:
        """Remove the file, so no earlier secret survives a Factory with no `app_env_keys`."""
        ...
