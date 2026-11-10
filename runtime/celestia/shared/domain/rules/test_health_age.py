from datetime import UTC, datetime, timedelta

import pytest

from celestia.shared.domain.rules.health_age import health_archive_file, stale
from celestia.shared.domain.types.health_problem import HealthProblem

NOW = datetime(2026, 11, 10, 12, 0, tzinfo=UTC)
TTL = timedelta(hours=24)


@pytest.mark.parametrize(
    ("age", "answer"),
    [(timedelta(days=9), True), (timedelta(hours=24, seconds=1), True), (timedelta(hours=24), False)],
)
def test_should_answer_whether_a_problem_is_older_than_the_ttl_when_the_age_is_given(age, answer):
    # Arrange
    target = HealthProblem("dm-recipient", "no Agent has that name", NOW - age)

    # Act
    result = stale(target, NOW, TTL)

    # Assert
    assert result is answer


def test_should_name_the_archive_file_by_utc_day_when_the_moment_is_given():
    # Arrange
    target = health_archive_file

    # Act
    result = target(datetime(2026, 11, 10, 23, 59, tzinfo=UTC))

    # Assert
    assert result == "archive/health-problems/2026-11-10.jsonl"
