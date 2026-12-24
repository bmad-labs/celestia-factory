import os
import stat
from pathlib import Path

_WRITE_BITS = stat.S_IWUSR | stat.S_IWGRP | stat.S_IWOTH


class PosixFilePermissionsApi:
    def set_read_only(self, folder: Path, read_only: bool) -> None:
        for directory, _, files in os.walk(folder):
            for name in files:
                path = Path(directory, name)
                mode = path.lstat().st_mode
                if stat.S_ISLNK(mode):
                    continue
                mode = stat.S_IMODE(mode)
                path.chmod(mode & ~_WRITE_BITS if read_only else mode | stat.S_IWUSR)
