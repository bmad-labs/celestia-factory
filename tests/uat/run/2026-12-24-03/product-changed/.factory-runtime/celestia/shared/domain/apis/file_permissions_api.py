from pathlib import Path
from typing import Protocol


class FilePermissionsApi(Protocol):
    def set_read_only(self, folder: Path, read_only: bool) -> None:
        """Clear the write bits of every file below `folder`, or give the owner write back.

        Folders keep their bits, so git can still replace files. Symbolic links are skipped.
        """
        ...
