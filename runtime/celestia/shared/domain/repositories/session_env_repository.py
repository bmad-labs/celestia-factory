from collections.abc import Mapping
from pathlib import Path
from typing import Protocol


class SessionEnvRepository(Protocol):
    """One launch's environment, handed to `factory-exec` in a private file, never on a command line."""

    def write(self, session_id: str, environment: Mapping[str, str]) -> Path:
        """Write the file, readable by the owner only, and return its path."""
        ...
