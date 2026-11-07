from datetime import UTC, datetime

from celestia.shared.domain.rules.shared_overhead import StoryMove, active_on_day, split_overhead

DAY_START = datetime(2026, 11, 2, 0, 0, tzinfo=UTC)
DAY_END = datetime(2026, 11, 3, 0, 0, tzinfo=UTC)


def _move(hour, state):
    return StoryMove(datetime(2026, 11, 2, hour, 0, tzinfo=UTC), state)


def test_should_split_a_days_shared_cost_when_two_stories_are_active():
    # Arrange
    total = 8.0

    # Act
    parts = split_overhead(total, ["7-1", "7-2"])

    # Assert
    assert parts == {"7-1": 4.0, "7-2": 4.0}


def test_should_give_the_remainder_to_the_smallest_story_id_when_a_day_is_split():
    # Arrange
    total = 10.0

    # Act
    parts = split_overhead(total, ["7-2", "7-1", "7-3"])

    # Assert
    assert parts == {"7-1": 3.3334, "7-2": 3.3333, "7-3": 3.3333}
    assert round(sum(parts.values()), 4) == total


def test_should_give_no_share_when_no_story_was_active():
    # Arrange
    total = 8.0

    # Act
    parts = split_overhead(total, [])

    # Assert
    assert parts == {}


def test_should_count_a_story_active_when_its_state_at_midnight_was_running():
    # Arrange
    moves = {
        "7-1": [_move(0, "building")],
        "7-2": [StoryMove(datetime(2026, 11, 1, 15, 0, tzinfo=UTC), "building")],
        "7-3": [StoryMove(datetime(2026, 11, 1, 15, 0, tzinfo=UTC), "merged")],
    }

    # Act
    active = active_on_day(moves, DAY_START, DAY_END)

    # Assert
    assert active == ("7-1", "7-2")


def test_should_count_a_story_active_when_it_had_a_move_that_day():
    # Arrange
    moves = {"7-4": [StoryMove(datetime(2026, 11, 1, 15, 0, tzinfo=UTC), "parked"), _move(9, "claimed")]}

    # Act
    active = active_on_day(moves, DAY_START, DAY_END)

    # Assert
    assert active == ("7-4",)


def test_should_count_no_story_active_when_every_story_was_parked_before_midnight():
    # Arrange
    moves = {
        "7-1": [StoryMove(datetime(2026, 11, 1, 15, 0, tzinfo=UTC), "parked")],
        "7-2": [StoryMove(datetime(2026, 11, 1, 16, 0, tzinfo=UTC), "merged")],
    }

    # Act
    active = active_on_day(moves, DAY_START, DAY_END)

    # Assert
    assert active == ()
