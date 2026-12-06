import json
from datetime import UTC, datetime, timedelta

from celestia.modules.clocks.models.requests.archive_stale_health_request import (
    ArchiveStaleHealthRequest,
)
from celestia.modules.clocks.usecases.archive_stale_health_usecase import ArchiveStaleHealthUseCase
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.constants.limits import HEALTH_PROBLEM_TTL_HOURS
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.json_health_problem_repository import JsonHealthProblemRepository
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository

NOW = datetime(2026, 11, 10, 12, 0, tzinfo=UTC)
TTL = timedelta(hours=HEALTH_PROBLEM_TTL_HOURS)
ARCHIVE = "archive/health-problems/2026-11-10.jsonl"


class FakeClock:
    def __init__(self, now):
        self._now = now

    def now(self):
        return self._now


def _use_case(tmp_path, problems):
    health = JsonHealthProblemRepository(tmp_path / "registry" / "health.json")
    for key, message, since in problems:
        health.add(key, message, since)
    records = JsonlRecordRepository(
        tmp_path,
        FileWriteJournal(tmp_path / "registry" / "write-journal.txt"),
        JsonschemaValidator(),
    )
    return ArchiveStaleHealthUseCase(health, records, FakeClock(NOW)), health, records


def _archived(tmp_path):
    path = tmp_path / ARCHIVE
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def test_should_move_a_problem_to_the_archive_when_it_is_older_than_the_ttl(tmp_path):
    # Arrange
    since = NOW - TTL - timedelta(hours=1)
    target, health, records = _use_case(tmp_path, [("dm-recipient", "no Agent has that name", since)])

    # Act
    target.execute(ArchiveStaleHealthRequest())

    # Assert
    assert [line["key"] for line in _archived(tmp_path)] == ["dm-recipient"]
    assert health.problems() == []
    assert records.records("health.jsonl") == []


def test_should_keep_a_problem_when_it_is_younger_than_the_ttl(tmp_path):
    # Arrange
    since = NOW - TTL + timedelta(hours=1)
    target, health, _ = _use_case(tmp_path, [("dm-recipient", "no Agent has that name", since)])

    # Act
    target.execute(ArchiveStaleHealthRequest())

    # Assert
    assert [problem.key for problem in health.problems()] == ["dm-recipient"]
    assert _archived(tmp_path) == []


def test_should_write_nothing_when_no_problem_is_stale(tmp_path):
    # Arrange
    target, health, _ = _use_case(tmp_path, [])

    # Act
    target.execute(ArchiveStaleHealthRequest())

    # Assert
    assert health.problems() == []
    assert not (tmp_path / "archive").exists()


def test_should_keep_the_key_message_and_since_in_the_archived_record(tmp_path):
    # Arrange
    since = NOW - timedelta(days=9, hours=1)
    target, _, _ = _use_case(tmp_path, [("dm-recipient", "no Agent has that name", since)])

    # Act
    target.execute(ArchiveStaleHealthRequest())

    # Assert
    assert _archived(tmp_path) == [
        {
            "key": "dm-recipient",
            "message": "no Agent has that name",
            "since": since.isoformat(),
            "archived_at": NOW.isoformat(),
        }
    ]


def test_should_archive_each_stale_problem_once_when_the_loop_runs_twice(tmp_path):
    # Arrange
    since = NOW - timedelta(days=2)
    target, health, _ = _use_case(
        tmp_path,
        [
            ("dm-recipient", "no Agent has that name", since),
            ("sync:main-staging", "main does not merge into staging", since),
        ],
    )

    # Act
    target.execute(ArchiveStaleHealthRequest())
    target.execute(ArchiveStaleHealthRequest())

    # Assert
    assert [line["key"] for line in _archived(tmp_path)] == ["dm-recipient", "sync:main-staging"]
    assert health.problems() == []


def test_should_keep_an_obligation_problem_when_it_is_older_than_the_ttl(tmp_path):
    # Arrange
    since = NOW - TTL - timedelta(hours=1)
    key = "runner:obligation:run:1-2:validating:rec-1"
    target, health, _ = _use_case(tmp_path, [(key, "the row is overdue", since)])

    # Act
    target.execute(ArchiveStaleHealthRequest())

    # Assert
    assert [problem.key for problem in health.problems()] == [key]
    assert _archived(tmp_path) == []
