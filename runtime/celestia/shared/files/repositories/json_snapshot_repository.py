import json
import os
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from celestia.shared.domain.repositories.write_journal import WriteJournal
from celestia.shared.files.repositories.factory_files import (
    free_archive_path,
    fsync_directory,
    relative_path,
    write_all,
)

SNAPSHOT_SUFFIX = ".json"


class JsonSnapshotRepository:
    """`.factory/` snapshots, replaced whole: old version to `archive/`, then temp file, `fsync`, rename."""

    def __init__(
        self,
        factory_root: Path,
        journal: WriteJournal,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._factory_root = factory_root
        self._journal = journal
        self._now = now

    def read(self, name: str) -> dict[str, Any] | None:
        """The current document, or None when it was never written; a body that is not an object raises.

        A file that exists with `null`, `[]` or a number in it is a fault, not an absent snapshot: `None`
        stays the one answer for "never written", so a reader can tell the two apart.
        """
        try:
            text = (self._factory_root / relative_path(name, SNAPSHOT_SUFFIX)).read_text(encoding="utf-8")
        except FileNotFoundError:
            return None
        document = json.loads(text)
        if not isinstance(document, dict):
            # The body comes from a file, not from a caller, so a bad body is a bad value (TRY004).
            raise ValueError(  # noqa: TRY004
                f"{name} holds no JSON object ({type(document).__name__})"
            )
        return document

    def replace(self, name: str, document: Mapping[str, Any]) -> None:
        relative = relative_path(name, SNAPSHOT_SUFFIX)
        file_path = self._factory_root / relative
        # Serialize first: a document that cannot be written must leave no archive entry.
        content = (json.dumps(document, ensure_ascii=False, indent=2) + "\n").encode("utf-8")
        file_path.parent.mkdir(parents=True, exist_ok=True)
        self._journal.note(str(relative))
        if file_path.exists():
            archived = free_archive_path(self._factory_root, relative, self._now())
            _write_synced(archived, file_path.read_bytes(), os.O_EXCL)
            fsync_directory(archived.parent)
        temporary = file_path.with_name(file_path.name + ".tmp")
        _write_synced(temporary, content, os.O_TRUNC)
        os.replace(temporary, file_path)
        fsync_directory(file_path.parent)


def _write_synced(path: Path, data: bytes, mode_flag: int) -> None:
    descriptor = os.open(path, os.O_WRONLY | os.O_CREAT | mode_flag, 0o644)
    try:
        write_all(descriptor, data)
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
