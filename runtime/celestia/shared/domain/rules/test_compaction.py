from datetime import UTC, datetime

import pytest

from celestia.shared.domain.entities.config import Profile
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.compaction import (
    checkpoint_due,
    checkpoint_note,
    context_due,
    context_pct,
    focus_note,
    idle_due,
    latest_checkpoint,
    shows_focus_note,
)

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
STARTED = datetime(2026, 11, 2, 8, 0, tzinfo=UTC)
CHECKPOINT = "0199a6f0-0800-7000-8000-000000000800"
PROFILE = Profile(
    model="sonnet",
    effort="high",
    autocompact_window=500_000,
    active_compact_at=0.80,
    active_compact_idle_min=40,
    active_compact_idle_min_tokens=100_000,
    late_checkpoint_at=0.90,
    checkpoint_wait_min=10,
    max_compactions=3,
    max_rss_mb=6144,
)


def _note(scope: str = "checkpoint", record_id: str = CHECKPOINT, at: datetime = NOW) -> Record:
    """One handover line with a chosen id, which `Record.create` would mint instead."""
    time = at.isoformat(timespec="milliseconds").replace("+00:00", "Z")
    return Record(
        record_id, time, "po", "handover.written", f"po:handover:{record_id}", {"scope": scope, "text": "x"}
    )


def test_should_fire_the_context_trigger_exactly_at_the_share_when_the_window_is_given():
    # Arrange
    below, at = 399_999, 400_000

    # Act
    results = (context_due(below, PROFILE), context_due(at, PROFILE))

    # Assert
    assert results == (False, True)


def test_should_fire_no_context_trigger_when_no_reading_answers_it():
    # Arrange
    tokens = None

    # Act
    result = context_due(tokens, PROFILE)

    # Assert
    assert result is False


@pytest.mark.parametrize(
    ("idle_minutes", "tokens", "cost", "baseline", "expected"),
    [
        (40, 100_000, 4.21, None, True),
        (39, 100_000, 4.21, None, False),
        (40, 99_999, 4.21, None, False),
        (40, 100_000, 4.21, 4.20, True),
        (40, 100_000, 4.21, 4.21, False),
        (90, 100_000, 4.21, 4.21, False),
        (None, 100_000, 4.21, None, False),
        (40, None, 4.21, None, False),
        (40, 100_000, None, None, False),
    ],
    ids=[
        "no-baseline",
        "too-soon",
        "too-few-tokens",
        "above-baseline",
        "equal-to-baseline",
        "quiet-session",
        "no-clock",
        "no-tokens",
        "no-cost",
    ],
)
def test_should_answer_the_idle_trigger_when_the_three_conditions_are_evaluated(
    idle_minutes, tokens, cost, baseline, expected
):
    # Arrange
    idle_seconds = None if idle_minutes is None else idle_minutes * 60

    # Act
    result = idle_due(idle_seconds, tokens, cost, baseline, PROFILE)

    # Assert
    assert result is expected


@pytest.mark.parametrize(("share", "expected"), [(89.9, False), (90.0, True), (95.4, True), (None, False)])
def test_should_ask_for_a_checkpoint_at_the_late_share_when_the_context_is_measured(share, expected):
    # Arrange
    measured = share

    # Act
    result = checkpoint_due(measured, PROFILE)

    # Assert
    assert result is expected


def test_should_measure_the_context_share_in_percent_when_the_window_is_given():
    # Arrange
    tokens, window = 250_000, 500_000

    # Act
    result = context_pct(tokens, window)

    # Assert
    assert result == 50.0


def test_should_answer_no_share_when_the_profile_holds_no_window():
    # Arrange
    window = 0

    # Act
    result = context_pct(1, window)

    # Assert
    assert result is None


def test_should_word_the_focus_note_exactly_when_a_checkpoint_id_is_given():
    # Arrange
    checkpoint_id = CHECKPOINT

    # Act
    result = focus_note(checkpoint_id)

    # Assert
    assert result == (
        "/compact Keep the current task, open threads and decisions in progress. The full state is in "
        f"checkpoint {CHECKPOINT} (celestia records show --record handover --id {CHECKPOINT})."
    )


def test_should_word_the_hook_note_exactly_when_the_share_is_given():
    # Arrange
    share = 91.4

    # Act
    result = checkpoint_note(share)

    # Assert
    assert result == (
        "Context is at 91 % of its compaction point and no state checkpoint exists yet. "
        "The checkpoint command is celestia handover write --scope checkpoint."
    )


def test_should_take_the_newest_checkpoint_of_this_session_when_the_log_is_read():
    # Arrange
    records = [_note(at=STARTED), _note("story", "0199a6f0-0002-7000-8000-000000000002"), _note()]

    # Act
    result = latest_checkpoint(records, STARTED)

    # Assert
    assert result is not None
    assert result.id == CHECKPOINT


def test_should_leave_out_the_checkpoint_the_last_compaction_used_when_one_is_excluded():
    # Arrange
    older = "0199a6f0-0003-7000-8000-000000000003"
    records = [_note(record_id=older)]

    # Act
    result = latest_checkpoint(records, STARTED, older)

    # Assert
    assert result is None


def test_should_answer_none_when_the_newest_checkpoint_was_used_and_an_older_one_exists():
    # Arrange
    older = "0199a6f0-0003-7000-8000-000000000003"
    records = [_note(record_id=older, at=STARTED), _note()]

    # Act
    result = latest_checkpoint(records, STARTED, CHECKPOINT)

    # Assert
    assert result is None


def test_should_leave_out_a_checkpoint_of_another_session_when_it_is_older_than_the_start():
    # Arrange
    records = [_note(at=datetime(2026, 11, 1, 9, 0, tzinfo=UTC))]

    # Act
    result = latest_checkpoint(records, STARTED)

    # Assert
    assert result is None


NOTE = focus_note(CHECKPOINT)


@pytest.mark.parametrize(
    ("captured", "expected"),
    [
        (f"❯ {NOTE}", True),
        ("❯ /compact", True),
        (f"❯ {NOTE[:60]}\n  {NOTE[60:120]}\n  {NOTE[120:]}", True),
        (f"❯ {NOTE[90:]}", True),
        (f"❯ {NOTE[:90]}", True),
        (f"❯ handover --id {CHECKPOINT[:22]}", True),
        (f"❯ (celestia records show --record\n  handover --id {CHECKPOINT[:22]}", True),
        (f"❯ {CHECKPOINT}", False),
        ("❯ open threads and decisions in", False),
        (f"❯ handover --id {CHECKPOINT[:22]} is wrong", False),
        (f"❯ {NOTE.replace(CHECKPOINT, '0199a6f0-0800-7000-8000-000000000111')}", True),
        (f"❯ {NOTE} and one word of the User", False),
        ("❯ /compact keep my own words", False),
        ("❯ the User's own draft", False),
        (f"❯ my words {NOTE[90:]}", False),
        (f"{NOTE}\n❯ ", False),
        ("❯ ", False),
        ("no prompt line", False),
    ],
    ids=[
        "whole-note",
        "bare-command",
        "wrapped-note",
        "only-the-end-is-in-view",
        "half-cleared",
        "only-the-middle-is-in-view",
        "two-middle-rows",
        "bare-id",
        "words-without-the-id",
        "middle-and-own-words",
        "older-checkpoint",
        "note-and-a-word",
        "own-focus-text",
        "own-draft",
        "own-words-before-the-end",
        "note-above-the-prompt",
        "empty-prompt",
        "no-prompt",
    ],
)
def test_should_know_the_focus_note_from_the_words_of_the_user(captured, expected):
    # Arrange
    target = shows_focus_note

    # Act
    shown = target(captured)

    # Assert
    assert shown is expected
