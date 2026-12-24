import json
import logging
import os
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from celestia.shared.domain.types.health_problem import HealthProblem
from celestia.shared.files.repositories.factory_files import fsync_directory, write_all

logger = logging.getLogger(__name__)


class JsonHealthProblemRepository:
    """`registry/health.json`, replaced whole by temp file, `fsync` and rename. Runner only, never committed."""

    def __init__(self, health_file: Path, now: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self._health_file = health_file
        self._now = now

    def problems(self) -> list[HealthProblem]:
        try:
            text = self._health_file.read_text(encoding="utf-8")
        except FileNotFoundError:
            return []
        try:
            document = json.loads(text)
            return [
                HealthProblem(entry["key"], entry["message"], datetime.fromisoformat(entry["since"]))
                for entry in document["problems"]
            ]
        except (ValueError, KeyError, TypeError) as error:
            # A broken list must not stop the runner from starting; the next failure adds its problem again.
            logger.warning("health file %s is corrupt (%r); starting it empty", self._health_file, error)
            self._write([])
            return []

    def add(self, key: str, message: str, now: datetime) -> None:
        problems = self.problems()
        since = next((problem.since for problem in problems if problem.key == key), now)
        others = [problem for problem in problems if problem.key != key]
        self._write([*others, HealthProblem(key, message, since)])

    def remove(self, key: str) -> None:
        problems = self.problems()
        remaining = [problem for problem in problems if problem.key != key]
        if len(remaining) != len(problems):
            self._write(remaining)

    def _write(self, problems: list[HealthProblem]) -> None:
        document = {
            "problems": [
                {"key": problem.key, "message": problem.message, "since": problem.since.isoformat()}
                for problem in problems
            ],
            "updated_at": self._now().isoformat(),
        }
        self._health_file.parent.mkdir(parents=True, exist_ok=True)
        temporary = self._health_file.with_name(self._health_file.name + ".tmp")
        descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        try:
            write_all(descriptor, (json.dumps(document, indent=2) + "\n").encode("utf-8"))
            os.fsync(descriptor)
        finally:
            os.close(descriptor)
        os.replace(temporary, self._health_file)
        fsync_directory(self._health_file.parent)
