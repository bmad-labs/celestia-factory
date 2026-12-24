import fcntl
import json
import os
import time
from collections.abc import Callable, Mapping
from datetime import UTC, datetime, timedelta
from pathlib import Path, PurePosixPath
from typing import Any

from celestia.shared.domain.apis.schema_validator import SchemaValidator
from celestia.shared.domain.constants.timings import RECORD_LOCK_WAIT
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.write_journal import WriteJournal
from celestia.shared.files.repositories.factory_files import (
    ARCHIVE,
    archive_folder,
    free_archive_path,
    fsync_directory,
    history_path,
    relative_path,
    write_all,
)
from celestia.shared.files.repositories.schema_files import SCHEMAS, bundled_schema
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

RECORD_SCHEMAS = SCHEMAS / "02-factory-records"
RECORD_KINDS = frozenset(
    path.name.removesuffix(".schema.json")
    for path in RECORD_SCHEMAS.glob("*.schema.json")
    if not path.name.startswith(("_", "P_"))
)
LOG_SUFFIX = ".jsonl"
# 06-data-modeling README, Write rules: a log over 5 MB rolls to archive/.
ROLLOVER_SIZE_BYTES = 5 * 1024 * 1024
LOCK_POLL_SECONDS = 0.01
# Read access lets an append check the last byte for a line cut by a crash.
APPEND_FLAGS = os.O_RDWR | os.O_APPEND | os.O_CREAT


class JsonlRecordRepository:
    """`.factory/` logs: one schema-checked JSON record per line, appended under `flock`.

    The runner is the only writer (D20), so the request id index lives in memory, filled from the
    file and its archives the first time a path is used.
    """

    def __init__(
        self,
        factory_root: Path,
        journal: WriteJournal,
        validator: SchemaValidator,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        lock_wait: timedelta = RECORD_LOCK_WAIT,
    ) -> None:
        self._factory_root = factory_root
        self._journal = journal
        self._validator = validator
        self._now = now
        self._lock_wait = lock_wait
        self._indexes: dict[PurePosixPath, dict[str, Record]] = {}
        self._schemas: dict[str, dict[str, Any]] = {}

    def append(self, path: str, record: Record) -> Record:
        relative = relative_path(path, LOG_SUFFIX)
        self._validate(record)
        line = _line(record)
        file_path = self._factory_root / relative
        file_path.parent.mkdir(parents=True, exist_ok=True)
        created = not file_path.exists()
        descriptor = self._open_locked(file_path)
        try:
            if created:
                fsync_directory(file_path.parent)
            first = self._index(relative).get(record.request_id)
            if first is not None:
                if first.same_content(record):
                    return first
                raise FactoryError(
                    ErrorCode.REQUEST_ID_REUSED,
                    f"{path}: request id {record.request_id} was used with different input; use a new request id",
                )
            self._journal.note(str(relative))
            if os.fstat(descriptor).st_size > ROLLOVER_SIZE_BYTES:
                archived = free_archive_path(self._factory_root, relative, self._now())
                os.rename(file_path, archived)
                rolled_descriptor, descriptor = descriptor, self._open_locked(file_path)
                os.close(rolled_descriptor)
                fsync_directory(archived.parent)
                fsync_directory(file_path.parent)
            _end_torn_line(descriptor)
            write_all(descriptor, line)
            os.fsync(descriptor)
            self._index(relative)[record.request_id] = record
            return record
        finally:
            os.close(descriptor)

    def tail(self, path: str, count: int) -> list[Record]:
        newest_first: list[Record] = []
        for file_path in reversed(self._files(relative_path(path, LOG_SUFFIX))):
            if len(newest_first) >= count:
                break
            newest_first.extend(reversed(_read_records(file_path)))
        return newest_first[: max(count, 0)][::-1]

    def find_by_request_id(self, path: str, request_id: str) -> Record | None:
        return self._index(relative_path(path, LOG_SUFFIX)).get(request_id)

    def records(self, path: str) -> list[Record]:
        return self._read_all(relative_path(path, LOG_SUFFIX))

    def append_history(self, path: str, fields: Mapping[str, Any]) -> None:
        """Append one plain history line under `.factory/archive/`; history has no kind and no schema."""
        self._write_line(history_path(path), _json_line(dict(fields), "history"))

    def log_paths(self, pattern: str) -> tuple[str, ...]:
        """Every live log and every archived copy a glob names, relative to `.factory/`, oldest first.

        A log whose live file is gone still reads through `records()` from its archive, so its path is
        named here too: the archive mirrors it as `archive/<path without suffix>/*<suffix>`.
        """
        named = {
            path.relative_to(self._factory_root).as_posix()
            for path in self._factory_root.glob(pattern)
            if path.is_file()
        }
        for archived in self._factory_root.glob(_archive_pattern(pattern)):
            named.add(_live_path(archived.relative_to(self._factory_root)))
        return tuple(sorted(named))

    def _validate(self, record: Record) -> None:
        if record.kind not in RECORD_KINDS:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"{record.kind} is not a known record kind")
        violation = self._validator.first_violation(record.to_dict(), self._schema(record.kind))
        if violation is not None:
            where = "/".join(str(part) for part in violation.path) or "record"
            raise FactoryError(ErrorCode.INPUT_INVALID, f"{record.kind} {where}: {violation.reason}")

    def _schema(self, kind: str) -> dict[str, Any]:
        """The kind's schema with every file it links to embedded, so one document validates alone."""
        if kind not in self._schemas:
            self._schemas[kind] = bundled_schema(f"{RECORD_SCHEMAS.name}/{kind}.schema.json")
        return self._schemas[kind]

    def _open_locked(self, file_path: Path) -> int:
        deadline = time.monotonic() + self._lock_wait.total_seconds()
        while True:
            descriptor = os.open(file_path, APPEND_FLAGS, 0o644)
            if not _lock(descriptor, deadline):
                os.close(descriptor)
                raise FactoryError(ErrorCode.LOCK_TIMEOUT)
            if _is_current(descriptor, file_path):
                return descriptor
            # Another writer rolled the file over while this one waited: lock the new file.
            os.close(descriptor)

    def _write_line(self, relative: PurePosixPath, line: bytes) -> None:
        """Journal the path, then append one line under the lock; a created file syncs its folder."""
        file_path = self._factory_root / relative
        file_path.parent.mkdir(parents=True, exist_ok=True)
        created = not file_path.exists()
        descriptor = self._open_locked(file_path)
        try:
            if created:
                fsync_directory(file_path.parent)
            self._journal.note(str(relative))
            _end_torn_line(descriptor)
            write_all(descriptor, line)
            os.fsync(descriptor)
        finally:
            os.close(descriptor)

    def _index(self, relative: PurePosixPath) -> dict[str, Record]:
        if relative not in self._indexes:
            self._indexes[relative] = {record.request_id: record for record in self._read_all(relative)}
        return self._indexes[relative]

    def _read_all(self, relative: PurePosixPath) -> list[Record]:
        return [record for file_path in self._files(relative) for record in _read_records(file_path)]

    def _files(self, relative: PurePosixPath) -> list[Path]:
        """The archived versions oldest first, then the current file."""
        folder = archive_folder(self._factory_root, relative)
        archived = sorted(folder.glob(f"*{LOG_SUFFIX}")) if folder.is_dir() else []
        current = self._factory_root / relative
        return [*archived, current] if current.exists() else archived


def _archive_pattern(pattern: str) -> str:
    """The glob that names the archives of the logs a glob names."""
    named = PurePosixPath(pattern)
    return str(PurePosixPath(ARCHIVE) / named.with_suffix("") / f"*{named.suffix}")


def _live_path(archived: PurePosixPath) -> str:
    """The log an archive file mirrors: `archive/runs/1-2/state/<stamp>.jsonl` names `runs/1-2/state.jsonl`."""
    return PurePosixPath(*archived.parts[1:-2], f"{archived.parts[-2]}{archived.suffix}").as_posix()


def _line(record: Record) -> bytes:
    return _json_line(record.to_dict(), record.kind)


def _json_line(document: Mapping[str, Any], name: str) -> bytes:
    try:
        line = json.dumps(document, ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    except ValueError as error:
        raise FactoryError(ErrorCode.INPUT_INVALID, f"{name}: {error}") from None
    return (line + "\n").encode("utf-8")


def _end_torn_line(descriptor: int) -> None:
    """Close a last line that a crash cut short, so the next record starts on its own line."""
    size = os.fstat(descriptor).st_size
    if size and os.pread(descriptor, 1, size - 1) != b"\n":
        write_all(descriptor, b"\n")


def _read_records(file_path: Path) -> list[Record]:
    records = []
    for line in file_path.read_bytes().splitlines():
        try:
            document = json.loads(line)
        except ValueError:
            # A line cut by a crash mid-write; the records around it are whole.
            continue
        records.append(Record.from_dict(document))
    return records


def _lock(descriptor: int, deadline: float) -> bool:
    while True:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return True
        except BlockingIOError:
            if time.monotonic() >= deadline:
                return False
            time.sleep(LOCK_POLL_SECONDS)


def _is_current(descriptor: int, file_path: Path) -> bool:
    try:
        on_disk = os.stat(file_path)
    except FileNotFoundError:
        return False
    opened = os.fstat(descriptor)
    return (opened.st_dev, opened.st_ino) == (on_disk.st_dev, on_disk.st_ino)
