import os
from pathlib import Path

# Installed packages hold thousands of files and are never a Blueprint part.
_SKIPPED_FOLDERS = frozenset({"node_modules"})


class FileBlueprintRepository:
    def files(self, blueprint: Path) -> list[str] | None:
        """Hidden entries (`.git/`, `.DS_Store`) are skipped, so they never make a part look present."""
        if not blueprint.is_dir():
            return None
        found = []
        for directory, folders, files in os.walk(blueprint):
            folders[:] = [
                name for name in folders if not name.startswith(".") and name not in _SKIPPED_FOLDERS
            ]
            found += [
                Path(directory, name).relative_to(blueprint).as_posix()
                for name in files
                if not name.startswith(".")
            ]
        return found
