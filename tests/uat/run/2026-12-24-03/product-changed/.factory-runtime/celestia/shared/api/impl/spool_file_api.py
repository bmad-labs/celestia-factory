import fcntl
import json
import logging
import os
import time
from datetime import timedelta
from pathlib import Path
from typing import Any

from celestia.shared.domain.constants.timings import RECORD_LOCK_WAIT
from celestia.shared.files.repositories.factory_files import write_all
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

LOCK_POLL_SECONDS = 0.01
READ_CHUNK_BYTES = 65536
APPEND_FLAGS = os.O_RDWR | os.O_APPEND | os.O_CREAT
# The drain creates nothing: no spool file means no report.
DRAIN_FLAGS = os.O_RDWR

logger = logging.getLogger(__name__)


class SpoolFileApi:
    """`spool/hooks.jsonl`: one JSON report per line, appended by hooks and drained by the runner (D13).

    Several hook processes write here at once, so every append and the drain take the file's `flock`.
    The drain removes only the lines it read: a line a hook is writing stays for the next drain.
    """

    def __init__(self, path: Path, lock_wait: timedelta = RECORD_LOCK_WAIT) -> None:
        self._path = path
        self._lock_wait = lock_wait

    def append(self, report: dict[str, Any]) -> None:
        line = _line(report)
        self._path.parent.mkdir(parents=True, exist_ok=True)
        descriptor = os.open(self._path, APPEND_FLAGS, 0o600)
        try:
            _lock(descriptor, self._deadline())
            write_all(descriptor, line)
            os.fsync(descriptor)
        finally:
            os.close(descriptor)

    def drain(self) -> list[dict[str, Any]]:
        try:
            descriptor = os.open(self._path, DRAIN_FLAGS, 0o600)
        except FileNotFoundError:
            return []
        try:
            _lock(descriptor, self._deadline())
            data = _read_all(descriptor)
            complete, tail = _split_at_last_line(data)
            _rewrite(descriptor, tail)
        finally:
            os.close(descriptor)
        return _reports(complete)

    def _deadline(self) -> float:
        return time.monotonic() + self._lock_wait.total_seconds()


def _line(report: dict[str, Any]) -> bytes:
    return (json.dumps(report, ensure_ascii=False, separators=(",", ":")) + "\n").encode("utf-8")


def _read_all(descriptor: int) -> bytes:
    chunks = []
    os.lseek(descriptor, 0, os.SEEK_SET)
    while chunk := os.read(descriptor, READ_CHUNK_BYTES):
        chunks.append(chunk)
    return b"".join(chunks)


def _split_at_last_line(data: bytes) -> tuple[bytes, bytes]:
    """The complete lines and the bytes after the last newline, which a hook may still be writing."""
    end = data.rfind(b"\n") + 1
    return data[:end], data[end:]


def _rewrite(descriptor: int, data: bytes) -> None:
    os.lseek(descriptor, 0, os.SEEK_SET)
    write_all(descriptor, data)
    os.ftruncate(descriptor, len(data))
    os.fsync(descriptor)


def _reports(lines: bytes) -> list[dict[str, Any]]:
    reports = []
    for line in lines.splitlines():
        try:
            report = json.loads(line)
        except ValueError:
            logger.warning("dropped a spool line that is not JSON")
            continue
        if not isinstance(report, dict):
            logger.warning("dropped a spool line that is not an object")
            continue
        reports.append(report)
    return reports


def _lock(descriptor: int, deadline: float) -> None:
    while True:
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
            return
        except BlockingIOError:
            if time.monotonic() >= deadline:
                raise FactoryError(ErrorCode.LOCK_TIMEOUT) from None
            time.sleep(LOCK_POLL_SECONDS)
