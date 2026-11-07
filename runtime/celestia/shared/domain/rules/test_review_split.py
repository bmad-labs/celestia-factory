from datetime import UTC, datetime

from celestia.shared.domain.rules.review_split import (
    open_reviews,
    review_share,
    story_of_prompt,
)
from celestia.shared.domain.rules.shared_overhead import StoryMove

SHA_71 = "9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e7f9a1b3c5d7e9f1a3b5c7d9e"
SHA_72 = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
ID_71 = "7-1"


def test_should_count_the_review_lead_delta_when_one_review_is_open():
    # Arrange
    delta = 2.5

    # Act
    share = review_share(delta, ID_71, {}, (ID_71,))

    # Assert
    assert share == 2.5


def test_should_split_the_review_lead_by_subagent_tokens_when_two_reviews_overlap():
    # Arrange
    delta = 6.0
    tokens = {ID_71: 3000, "7-2": 1000}

    # Act
    share = review_share(delta, ID_71, tokens, (ID_71, "7-2"))

    # Assert
    assert share == 4.5


def test_should_split_equally_when_a_subagent_transcript_is_unreadable():
    # Arrange
    delta = 6.0
    tokens = {ID_71: 3000}

    # Act
    share = review_share(delta, ID_71, tokens, (ID_71, "7-2"))

    # Assert
    assert share == 3.0


def test_should_keep_the_whole_delta_when_the_transcripts_name_one_review():
    # Arrange
    delta = 6.0
    tokens = {ID_71: 3000}

    # Act
    share = review_share(delta, ID_71, tokens, (ID_71,))

    # Assert
    assert share == 6.0


def test_should_name_every_review_open_at_the_moment_when_the_windows_are_read():
    # Arrange
    moves = {
        ID_71: [StoryMove(datetime(2026, 11, 2, 9, 0, tzinfo=UTC), "reviewing")],
        "7-2": [
            StoryMove(datetime(2026, 11, 2, 8, 0, tzinfo=UTC), "reviewing"),
            StoryMove(datetime(2026, 11, 2, 9, 30, tzinfo=UTC), "merged"),
        ],
        "7-3": [StoryMove(datetime(2026, 11, 2, 8, 0, tzinfo=UTC), "building")],
    }
    moments = [datetime(2026, 11, 2, 9, 15, tzinfo=UTC)]

    # Act
    overlaps = open_reviews(moves, moments)

    # Assert
    assert overlaps == ("7-1", "7-2")


def test_should_name_the_story_when_the_prompt_names_its_id():
    # Arrange
    prompt = "Review the Story 7-1 change at 9f2c1b7e4a6d."

    # Act
    story_id = story_of_prompt(prompt, ["7-1", "7-2"], {})

    # Assert
    assert story_id == "7-1"


def test_should_name_the_story_when_the_prompt_names_its_short_sha():
    # Arrange
    prompt = "Review PR 51 at 3f9a1c2b7d4e."

    # Act
    story_id = story_of_prompt(prompt, ["7-1", "7-2"], {SHA_72[:12]: "7-2", SHA_71[:12]: "7-1"})

    # Assert
    assert story_id == "7-2"


def test_should_name_no_story_when_the_prompt_names_neither():
    # Arrange
    prompt = "Review the diff at /tmp/review-2.2.diff."

    # Act
    story_id = story_of_prompt(prompt, ["7-1", "7-2"], {})

    # Assert
    assert story_id is None


def test_should_not_read_a_longer_story_id_as_a_shorter_one():
    # Arrange
    prompt = "Review the Story 7-10 change."

    # Act
    story_id = story_of_prompt(prompt, ["7-1", "7-10"], {})

    # Assert
    assert story_id == "7-10"
