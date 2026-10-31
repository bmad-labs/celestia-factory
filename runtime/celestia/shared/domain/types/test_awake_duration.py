from datetime import UTC, datetime, timedelta

from celestia.shared.domain.types.awake_duration import AwakeDuration

START = datetime(2026, 11, 1, 9, 0, tzinfo=UTC)
ONE_HOUR = timedelta(hours=1)


def test_should_leave_out_a_logged_sleep_when_it_lies_inside_the_span():
    # Arrange
    slept_from = START + timedelta(minutes=10)
    slept_to = slept_from + timedelta(minutes=30)

    # Act
    result = AwakeDuration.between(START, START + ONE_HOUR, [(slept_from, slept_to)])

    # Assert
    assert result.total_seconds == 30 * 60


def test_should_clip_a_logged_sleep_when_it_begins_before_the_span():
    # Arrange
    sleeps = [(START - timedelta(hours=9), START + timedelta(minutes=20))]

    # Act
    result = AwakeDuration.between(START, START + ONE_HOUR, sleeps)

    # Assert
    assert result.total_seconds == 40 * 60


def test_should_ignore_a_logged_sleep_outside_the_span_when_it_is_counted():
    # Arrange
    sleeps = [(START - timedelta(hours=2), START - ONE_HOUR)]

    # Act
    result = AwakeDuration.between(START, START + ONE_HOUR, sleeps)

    # Assert
    assert result.total_seconds == ONE_HOUR.total_seconds()


def test_should_answer_no_negative_time_when_the_sleeps_cover_the_whole_span():
    # Arrange
    sleeps = [(START - ONE_HOUR, START + 2 * ONE_HOUR), (START, START + ONE_HOUR)]

    # Act
    result = AwakeDuration.between(START, START + ONE_HOUR, sleeps)

    # Assert
    assert result.total_seconds == 0.0


def test_should_answer_the_whole_span_when_no_sleep_is_logged():
    # Arrange
    sleeps = []

    # Act
    result = AwakeDuration.between(START, START + ONE_HOUR, sleeps)

    # Assert
    assert result.seconds == ONE_HOUR.total_seconds()
