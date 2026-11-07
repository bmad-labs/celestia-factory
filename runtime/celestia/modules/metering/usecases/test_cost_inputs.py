from datetime import UTC, datetime, timedelta

from celestia.modules.metering.usecases.cost_inputs import (
    SessionStart,
    first_started,
    newest_starts,
    story_sessions,
)
from celestia.shared.domain.enums.role import Role

NOW = datetime(2026, 11, 7, 9, 0, tzinfo=UTC)
STORY = "7-1"
LAB = "lab-1"
DEV = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
OTHER_DEV = "9c4d5e6f-7a8b-4c9d-8e0f-1a2b3c4d5e6f"
VALIDATOR = "7a2b3c4d-5e6f-4a7b-9c8d-0e1f2a3b4c5d"
REVIEW_LEAD = "8b3c4d5e-6f7a-4b8c-9d0e-1f2a3b4c5d6e"


def _start(
    agent_id,
    session_id,
    started_at=NOW - timedelta(hours=4),
    story_id=None,
    model="claude-sonnet-5-5",
    role=None,
):
    return SessionStart(
        agent_id=agent_id,
        session_id=session_id,
        started_at=started_at,
        role=role,
        story_id=story_id,
        model=model,
        effort="high",
        autocompact_window=500000,
        transcript=None,
    )


def test_should_leave_out_a_dev_session_of_another_story_when_the_story_sessions_are_read():
    # Arrange
    starts = (
        _start(f"{LAB}-dev", DEV, story_id=STORY),
        _start(f"{LAB}-dev", OTHER_DEV, story_id="6-6"),
        _start(f"{LAB}-validator", VALIDATOR),
        _start("review-lead", REVIEW_LEAD, role=Role.REVIEW_LEAD),
    )

    # Act
    sessions = story_sessions(starts, STORY, LAB)

    # Assert
    assert [start.session_id for start in sessions] == [DEV, VALIDATOR, REVIEW_LEAD]


def test_should_keep_one_start_per_session_when_a_resume_wrote_a_second_one():
    # Arrange
    starts = (
        _start(f"{LAB}-dev", DEV, story_id=STORY),
        _start(f"{LAB}-dev", DEV, NOW - timedelta(hours=1), story_id=STORY, model="claude-opus-5-5"),
    )

    # Act
    [kept] = newest_starts(starts)

    # Assert
    assert (kept.session_id, kept.model) == (DEV, "claude-opus-5-5")


def test_should_keep_the_first_start_when_a_resumed_session_is_read():
    # Arrange
    starts = (
        _start(f"{LAB}-dev", DEV),
        _start(f"{LAB}-dev", DEV, NOW - timedelta(hours=1)),
    )

    # Act
    first = first_started(starts)

    # Assert
    assert first == {DEV: NOW - timedelta(hours=4)}
