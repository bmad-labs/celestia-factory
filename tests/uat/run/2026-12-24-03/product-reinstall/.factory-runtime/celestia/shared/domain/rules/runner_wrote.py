from collections.abc import Collection
from pathlib import PurePosixPath

FACTORY_FOLDER = ".factory"
ARCHIVE_FOLDER = "archive"
# Strays the runner already moved aside; they are its own writes from then on.
REJECTED_FOLDER = PurePosixPath(ARCHIVE_FOLDER) / "rejected"
TEMPORARY_SUFFIX = ".tmp"


def runner_wrote(path: str, journal: Collection[str]) -> bool:
    """Whether a changed path in the state worktree comes from a write the runner journaled.

    A journaled `.factory/` path also covers its snapshot temp file and its old versions, with the
    same suffix, in `archive/<path without suffix>/` (rollover and snapshot archive). Strays already
    moved to `archive/rejected/` are the runner's too, so a failed commit does not nest them again.
    """
    parts = PurePosixPath(path).parts
    if len(parts) < 2 or parts[0] != FACTORY_FOLDER:
        return False
    inside = PurePosixPath(*parts[1:])
    if inside.is_relative_to(REJECTED_FOLDER):
        return True
    for written in journal:
        written_path = PurePosixPath(written)
        if inside in (written_path, written_path.with_name(written_path.name + TEMPORARY_SUFFIX)):
            return True
        archive_folder = PurePosixPath(ARCHIVE_FOLDER) / written_path.with_suffix("")
        if inside.parent == archive_folder and inside.suffix == written_path.suffix:
            return True
    return False
