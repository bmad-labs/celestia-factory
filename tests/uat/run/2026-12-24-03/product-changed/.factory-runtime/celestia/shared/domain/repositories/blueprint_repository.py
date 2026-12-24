from pathlib import Path
from typing import Protocol


class BlueprintRepository(Protocol):
    """The User's Blueprint folder, read for file names only; the Factory never writes it."""

    def files(self, blueprint: Path) -> list[str] | None:
        """Every file below `blueprint`, relative to it with `/`; None when `blueprint` is not a folder."""
        ...
