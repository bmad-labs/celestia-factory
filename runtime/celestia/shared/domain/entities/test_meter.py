from datetime import UTC, datetime, timedelta

from celestia.shared.domain.entities.meter import MeterBaseline, MeterReading, MeterState, RateWindow

NOW = datetime(2026, 11, 2, 9, 12, 30, tzinfo=UTC)
RESET = datetime(2026, 11, 2, 14, 0, tzinfo=UTC)
READING = {
    "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    "cost_usd": 3.41,
    "model": "claude-sonnet-5-5",
    "context_tokens": 110000,
    "context_used_pct": 22,
    "five_hour": {"used_pct": 37.5, "resets_at": int(RESET.timestamp())},
    "seven_day": {"used_pct": 41.2, "resets_at": int((RESET + timedelta(days=4)).timestamp())},
    "cache_write_tokens": 18200,
    "recache_tokens_if_cold": 900,
    "written_at": "2026-11-02T09:12:30Z",
}


def test_should_read_every_field_when_the_document_is_a_meter_reading():
    # Arrange
    document = dict(READING)

    # Act
    result = MeterReading.from_document(document)

    # Assert
    assert result == MeterReading(
        session_id="6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
        cost_usd=3.41,
        written_at=NOW,
        model="claude-sonnet-5-5",
        context_tokens=110000,
        context_used_pct=22.0,
        five_hour=RateWindow(37.5, RESET),
        seven_day=RateWindow(41.2, RESET + timedelta(days=4)),
        cache_write_tokens=18200,
        recache_tokens_if_cold=900,
    )


def test_should_write_only_the_fields_the_status_line_gave_when_the_reading_is_serialized():
    # Arrange
    reading = MeterReading(
        session_id="6f1c2d3e",
        cost_usd=0.5,
        written_at=NOW,
        five_hour=RateWindow(37.5, RESET),
    )

    # Act
    result = reading.to_document()

    # Assert
    assert result == {
        "session_id": "6f1c2d3e",
        "cost_usd": 0.5,
        "written_at": "2026-11-02T09:12:30Z",
        "five_hour": {"used_pct": 37.5, "resets_at": int(RESET.timestamp())},
    }


def test_should_round_trip_the_reading_through_its_document_when_every_field_is_present():
    # Arrange
    reading = MeterReading.from_document(dict(READING))

    # Act
    result = MeterReading.from_document(reading.to_document())

    # Assert
    assert result == reading


def test_should_keep_the_meter_shape_when_the_window_reset_is_unix_epoch_and_the_date_is_iso():
    # Arrange
    document = dict(READING)

    # Act
    result = MeterReading.from_document(document).to_document()

    # Assert
    assert result["written_at"] == "2026-11-02T09:12:30Z"
    assert result["five_hour"]["resets_at"] == int(RESET.timestamp())


def test_should_refuse_a_document_that_is_not_a_reading_when_a_required_field_is_missing():
    # Arrange
    document = {name: value for name, value in READING.items() if name != "cost_usd"}

    # Act
    result = MeterReading.from_document(document)

    # Assert
    assert result is None


def test_should_count_a_reading_stamped_ahead_of_the_clock_as_fresh_when_the_guards_run():
    # Arrange
    reading = MeterReading.from_document(dict(READING) | {"written_at": "2026-11-02T09:20:00Z"})

    # Act
    result = reading.is_fresh(NOW, timedelta(minutes=5))

    # Assert
    assert result is True


def test_should_drop_a_reading_older_than_its_max_age_when_the_guards_run():
    # Arrange
    reading = MeterReading.from_document(dict(READING) | {"written_at": "2026-11-02T09:07:29Z"})

    # Act
    result = reading.is_fresh(NOW, timedelta(minutes=5))

    # Assert
    assert result is False


def test_should_round_trip_the_baselines_when_the_state_is_serialized():
    # Arrange
    state = MeterState(
        "2026-11-02",
        {
            "6f1c2d3e": MeterBaseline(3.41, 1.0, "2026-11-02", "dev"),
            "7a2b3c4d": MeterBaseline(2.0, 0.0, "2026-11-02"),
        },
    )

    # Act
    result = MeterState.from_document(state.to_document())

    # Assert
    assert result == state


def test_should_drop_a_broken_entry_and_keep_the_rest_when_the_state_holds_one():
    # Arrange
    document = {
        "day": "2026-11-02",
        "sessions": {
            "good": {"cost_usd": 3.0, "baseline_usd": 1.0, "day": "2026-11-02"},
            "bad": {"cost_usd": "three", "baseline_usd": 1.0, "day": "2026-11-02"},
        },
    }

    # Act
    result = MeterState.from_document(document)

    # Assert
    assert result == MeterState("2026-11-02", {"good": MeterBaseline(3.0, 1.0, "2026-11-02")})


def test_should_never_count_below_zero_when_the_reading_sits_under_its_baseline():
    # Arrange
    baseline = MeterBaseline(1.0, 2.0, "2026-11-02")

    # Act
    result = baseline.spend_usd()

    # Assert
    assert result == 0.0
