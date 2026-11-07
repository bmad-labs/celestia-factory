import pytest

from celestia.shared.domain.rules.cost_windows import session_cost


@pytest.mark.parametrize(
    ("readings", "starts_at_zero", "expected"),
    [
        # A session read once is only a baseline unless it began with this Story.
        ([3.41], False, 0.0),
        ([3.41], True, 3.41),
        # A session that starts after the claim began at $0, so its first reading counts in full.
        ([0.0, 1.25, 2.5], True, 2.5),
        # A session that already ran before the Story adds only what it spent while the Story ran.
        ([8.0, 9.5, 12.0], False, 4.0),
        # A reading that never moves adds nothing, however often it is read.
        ([4.0, 4.0, 4.0], False, 0.0),
    ],
)
def test_should_sum_the_positive_steps_when_one_session_is_counted(readings, starts_at_zero, expected):
    # Arrange
    target = session_cost

    # Act
    cost = target(readings, starts_at_zero=starts_at_zero)

    # Assert
    assert cost == expected


def test_should_start_a_new_baseline_when_a_session_reading_drops():
    # Arrange
    readings = [3.0, 5.0, 1.0, 2.5]

    # Act
    cost = session_cost(readings)

    # Assert
    assert cost == 3.5


def test_should_count_a_dev_session_from_zero_when_it_starts_after_the_claim():
    # Arrange
    readings = [0.4, 0.9, 1.6]

    # Act
    cost = session_cost(readings, starts_at_zero=True)

    # Assert
    assert cost == 1.6
