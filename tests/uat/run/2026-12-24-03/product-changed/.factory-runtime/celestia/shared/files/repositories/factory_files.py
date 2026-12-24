import os
from datetime import UTC, datetime, timedelta
from pathlib import Path, PurePosixPath

from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

ARCHIVE = "archive"
# Fixed width, so archive names sort in time order.
ARCHIVE_STAMP_FORMAT = "%Y%m%dT%H%M%S%fZ"


def relative_path(path: str, suffix: str) -> PurePosixPath:
    """Check that a caller path names a `suffix` file inside `.factory/`, outside `archive/`."""
    relative = PurePosixPath(path)
    if (
        relative.is_absolute()
        or ".." in relative.parts
        or relative.suffix != suffix
        # APFS ignores case, so `Archive/` is the same folder.
        or relative.parts[0].casefold() == ARCHIVE
    ):
        raise FactoryError(ErrorCode.INPUT_INVALID, f"{path} is not a {suffix} file inside .factory/")
    return relative


def history_path(path: str) -> PurePosixPath:
    """Check that a caller path names a `.jsonl` history file inside `.factory/archive/`."""
    relative = PurePosixPath(path)
    if (
        relative.is_absolute()
        or ".." in relative.parts
        or relative.suffix != ".jsonl"
        or len(relative.parts) < 2
        or relative.parts[0].casefold() != ARCHIVE
    ):
        raise FactoryError(
            ErrorCode.INPUT_INVALID, f"{path} is not a .jsonl history file inside .factory/archive/"
        )
    return relative


def archive_folder(factory_root: Path, relative: PurePosixPath) -> Path:
    """`archive/<path without its suffix>/`: where old versions of one file go."""
    return factory_root / ARCHIVE / relative.with_suffix("")


def free_archive_path(factory_root: Path, relative: PurePosixPath, now: datetime) -> Path:
    """A new, unused archive file name for `relative` at `now`. Nothing in `archive/` is ever replaced."""
    folder = archive_folder(factory_root, relative)
    folder.mkdir(parents=True, exist_ok=True)
    moment = now.astimezone(UTC)
    while True:
        candidate = folder / f"{moment.strftime(ARCHIVE_STAMP_FORMAT)}{relative.suffix}"
        if not candidate.exists():
            return candidate
        moment += timedelta(microseconds=1)


def fsync_directory(folder: Path) -> None:
    """Make a rename or a new file in `folder` survive a crash."""
    descriptor = os.open(folder, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def write_all(descriptor: int, data: bytes) -> None:
    """Write every byte; `os.write` may write fewer than asked."""
    view = memoryview(data)
    while view:
        view = view[os.write(descriptor, view) :]


def replace_file(path: Path, data: bytes, mode: int = 0o600) -> None:
    """Replace `path` whole with `data`: temp file, `fsync`, rename. A reader sees the old or the new file."""
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    try:
        os.fchmod(descriptor, mode)
        write_all(descriptor, data)
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    os.replace(temporary, path)
    fsync_directory(path.parent)
