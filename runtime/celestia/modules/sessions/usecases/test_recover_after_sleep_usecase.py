from datetime import UTC, datetime, timedelta

from celestia.modules.sessions.models.requests.recover_after_sleep_request import (
    RecoverAfterSleepRequest,
)
from celestia.modules.sessions.usecases.recover_after_sleep_usecase import RecoverAfterSleepUseCase
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository

BEFORE = datetime(2026, 11, 1, 23, 10, tzinfo=UTC)
NIGHT = timedelta(hours=7, minutes=52)


class FakeClock:
    """Answers `readings` in order, one reading per `now` call; `monotonic` reads that same reading."""

    def __init__(self, readings):
        self.readings = list(readings)
        self.current = self.readings[0]

    def now(self):
        self.current = self.readings.pop(0)
        return self.current[0]

    def monotonic(self):
        return self.current[1]


def _target(tmp_path, readings):
    records = JsonlRecordRepository(
        tmp_path / ".factory", FileWriteJournal(tmp_path / "write-journal.txt"), JsonschemaValidator()
    )
    return RecoverAfterSleepUseCase(FakeClock(readings), records), records


def _run(target) -> object:
    return target.execute(RecoverAfterSleepRequest())


def test_should_log_nothing_when_the_first_tick_has_no_earlier_reading(tmp_path):
    # Arrange
    target, records = _target(tmp_path, [(BEFORE, 1000.0)])

    # Act
    result = _run(target)

    # Assert
    assert result.sleep_seconds == 0
    assert records.records("runner/sleeps.jsonl") == []


def test_should_log_nothing_when_the_two_clocks_move_together(tmp_path):
    # Arrange
    target, records = _target(tmp_path, [(BEFORE, 1000.0), (BEFORE + timedelta(seconds=5), 1005.0)])

    # Act
    _run(target)
    result = _run(target)

    # Assert
    assert result.sleep_seconds == 0
    assert records.records("runner/sleeps.jsonl") == []


def test_should_write_nothing_when_the_wall_clock_went_back(tmp_path):
    # Arrange
    target, records = _target(tmp_path, [(BEFORE, 1000.0), (BEFORE - timedelta(minutes=3), 1005.0)])

    # Act
    _run(target)
    result = _run(target)

    # Assert
    assert result.sleep_seconds == 0
    assert records.records("runner/sleeps.jsonl") == []


def test_should_write_one_runner_sleep_when_the_wall_clock_jumped_over_sixty_seconds(tmp_path):
    # Arrange
    target, records = _target(tmp_path, [(BEFORE, 1000.0), (BEFORE + NIGHT, 1005.0)])

    # Act
    _run(target)
    result = _run(target)

    # Assert
    [record] = records.records("runner/sleeps.jsonl")
    assert record.kind == "runner.sleep"
    assert record.agent == "runner"
    assert record.fields == {
        "from": "2026-11-01T23:10:00Z",
        "to": "2026-11-02T07:02:00Z",
        "seconds": int(NIGHT.total_seconds()),
    }
    assert result.sleep_seconds == int(NIGHT.total_seconds())


def test_should_name_the_interval_in_the_request_id_when_a_sleep_is_logged(tmp_path):
    # Arrange
    target, records = _target(tmp_path, [(BEFORE, 1000.0), (BEFORE + NIGHT, 1005.0)])

    # Act
    _run(target)
    _run(target)

    # Assert
    [record] = records.records("runner/sleeps.jsonl")
    assert record.request_id == "runner:sleep:2026-11-01T23:10"


def test_should_log_one_sleep_per_gap_when_two_sleeps_follow_each_other(tmp_path):
    # Arrange
    target, records = _target(
        tmp_path,
        [
            (BEFORE, 1000.0),
            (BEFORE + NIGHT, 1005.0),
            (BEFORE + NIGHT + timedelta(seconds=5), 1010.0),
            (BEFORE + NIGHT + timedelta(hours=8), 1015.0),
        ],
    )

    # Act
    for _ in range(4):
        _run(target)

    # Assert
    assert len(records.records("runner/sleeps.jsonl")) == 2
