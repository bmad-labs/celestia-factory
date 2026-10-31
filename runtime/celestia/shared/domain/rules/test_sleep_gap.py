from datetime import UTC, datetime, timedelta
from typing import Any

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.sleep_gap import intervals, slept_seconds

BEFORE = datetime(2026, 11, 1, 23, 10, tzinfo=UTC)
NOW = datetime(2026, 11, 2, 7, 2, tzinfo=UTC)


def _sleep(fields: dict[str, Any], request_id: str = "runner:sleep:2026-11-01T23:10") -> Record:
    return Record.create("runner", "runner.sleep", request_id, fields, NOW)


def test_should_answer_the_wall_lead_when_the_mac_slept():
    # Arrange
    wall_before, monotonic_before = BEFORE, 1000.0
    wall_now, monotonic_now = NOW, 1005.0

    # Act
    result = slept_seconds(wall_before, monotonic_before, wall_now, monotonic_now)

    # Assert
    assert result == (NOW - BEFORE).total_seconds() - 5


def test_should_answer_about_zero_when_the_two_clocks_moved_together():
    # Arrange
    wall_before, monotonic_before = BEFORE, 1000.0
    wall_now, monotonic_now = BEFORE + timedelta(seconds=5), 1005.0

    # Act
    result = slept_seconds(wall_before, monotonic_before, wall_now, monotonic_now)

    # Assert
    assert result == 0.0


def test_should_answer_a_negative_number_when_the_wall_clock_went_back():
    # Arrange
    wall_before, monotonic_before = BEFORE, 1000.0
    wall_now, monotonic_now = BEFORE - timedelta(minutes=3), 1005.0

    # Act
    result = slept_seconds(wall_before, monotonic_before, wall_now, monotonic_now)

    # Assert
    assert result < 0


def test_should_read_every_logged_interval_when_the_sleep_log_holds_records():
    # Arrange
    records = [
        _sleep({"from": "2026-11-01T23:10:00Z", "to": "2026-11-02T07:02:00Z", "seconds": 28320}),
        Record.create("runner", "session.started", "s", {}, NOW),
    ]

    # Act
    result = intervals(records)

    # Assert
    assert result == [(BEFORE, NOW)]


def test_should_skip_a_line_whose_dates_do_not_read_when_intervals_are_read():
    # Arrange
    records = [
        _sleep({"from": "last night", "to": "2026-11-02T07:02:00Z", "seconds": 28320}, "a"),
        _sleep({"from": "2026-11-01T23:10:00Z", "to": 7, "seconds": 28320}, "b"),
        _sleep({"from": "2026-11-02T07:02:00Z", "to": "2026-11-01T23:10:00Z", "seconds": 28320}, "c"),
        _sleep({"from": "2026-11-01T23:10:00Z", "to": "2026-11-02T07:02:00Z", "seconds": 28320}, "d"),
    ]

    # Act
    result = intervals(records)

    # Assert
    assert result == [(BEFORE, NOW)]


def test_should_read_a_date_without_an_offset_as_utc_when_intervals_are_read():
    # Arrange
    records = [_sleep({"from": "2026-11-01T23:10:00", "to": "2026-11-02T07:02:00", "seconds": 28320})]

    # Act
    result = intervals(records)

    # Assert
    assert result == [(BEFORE, NOW)]
