import fcntl
import json
import os
import posixpath
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path, PurePosixPath
from typing import Any

from celestia.shared.domain.apis.schema_validator import SchemaValidator
from celestia.shared.domain.constants.timings import RECORD_LOCK_WAIT
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.write_journal import WriteJournal
from celestia.shared.files.repositories.factory_files import (
    archive_folder,
    free_archive_path,
    fsync_directory,
    relative_path,
    write_all,
)
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

SCHEMAS = Path(__file__).resolve().parent / "schemas"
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
            root = f"{RECORD_SCHEMAS.name}/{kind}.schema.json"
            linked: dict[str, dict[str, Any]] = {}
            pending = [root]
            while pending:
                relative = pending.pop()
                if relative in linked:
                    continue
                linked[relative] = _load_schema(relative)
                pending.extend(_linked_files(linked[relative], relative))
            schema = linked.pop(root)
            schema["$defs"] = linked
            self._schemas[kind] = schema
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


def _line(record: Record) -> bytes:
    try:
        line = json.dumps(record.to_dict(), ensure_ascii=False, separators=(",", ":"), allow_nan=False)
    except ValueError as error:
        raise FactoryError(ErrorCode.INPUT_INVALID, f"{record.kind}: {error}") from None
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


def _load_schema(relative: str) -> dict[str, Any]:
    schema = json.loads((SCHEMAS / relative).read_text(encoding="utf-8"))
    # An absolute id lets the relative `$ref`s of the design files resolve inside one bundle.
    schema["$id"] = (SCHEMAS / relative).as_uri()
    return schema


def _linked_files(node: Any, relative: str) -> list[str]:
    """Paths, relative to the schemas folder, of the other files that `$ref`s in `node` point to."""
    if isinstance(node, list):
        return [linked for item in node for linked in _linked_files(item, relative)]
    if not isinstance(node, dict):
        return []
    linked = [linked for value in node.values() for linked in _linked_files(value, relative)]
    reference = node.get("$ref")
    if isinstance(reference, str) and not reference.startswith("#"):
        linked.append(
            posixpath.normpath(posixpath.join(posixpath.dirname(relative), reference.split("#")[0]))
        )
    return linked
