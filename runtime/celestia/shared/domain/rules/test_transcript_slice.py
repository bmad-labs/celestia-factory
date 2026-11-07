from datetime import UTC, datetime, timedelta

import pytest

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.transcript_slice import (
    Window,
    crosses_compaction,
    in_window,
    kept_entries,
    run_windows,
    started_tool_ids,
)

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
STORY = "7-4"


def _record(to: str, minutes: int, *, kind: str = "run.state-changed") -> Record:
    return Record.create(
        "delivery-manager",
        kind,
        f"delivery-manager:run:{STORY}:{to}:{minutes}",
        {"story_id": STORY, "from": None, "to": to},
        NOW + timedelta(minutes=minutes),
    )


def _entry(kind: str, minutes: int, **fields) -> dict:
    return {"type": kind, "timestamp": (NOW + timedelta(minutes=minutes)).isoformat(), **fields}


def test_should_open_one_window_when_the_story_moves_from_claim_to_merge():
    # Arrange
    records = [_record("claimed", 0), _record("building", 60), _record("merged", 180)]

    # Act
    windows = run_windows(records)

    # Assert
    assert windows == (Window(NOW, NOW + timedelta(minutes=180)),)


def test_should_open_two_windows_when_a_parked_story_is_claimed_again():
    # Arrange
    records = [
        _record("claimed", 0),
        _record("parked", 60),
        _record("claimed", 120),
        _record("merged", 180),
    ]

    # Act
    windows = run_windows(records)

    # Assert
    assert windows == (
        Window(NOW, NOW + timedelta(minutes=60)),
        Window(NOW + timedelta(minutes=120), NOW + timedelta(minutes=180)),
    )


def test_should_keep_the_last_window_open_when_the_story_has_not_merged():
    # Arrange
    records = [_record("claimed", 0), _record("building", 60)]

    # Act
    windows = run_windows(records)

    # Assert
    assert windows == (Window(NOW, None),)


def test_should_answer_no_window_when_the_log_holds_no_state_move():
    # Arrange
    records = [_record("building", 60, kind="run.build-result")]

    # Act
    windows = run_windows(records)

    # Assert
    assert windows == ()


@pytest.mark.parametrize(
    ("minutes", "expected"),
    [
        # The move that opens the window is inside it; the next move is the first moment outside.
        (0, True),
        (59, True),
        (60, False),
        (-1, False),
    ],
)
def test_should_keep_the_start_and_drop_the_end_when_a_moment_is_checked(minutes, expected):
    # Arrange
    windows = (Window(NOW, NOW + timedelta(minutes=60)),)
    moment = NOW + timedelta(minutes=minutes)

    # Act
    inside = in_window(moment, windows)

    # Assert
    assert inside is expected


@pytest.mark.parametrize(
    "kind", ["attachment", "api-request-start", "api-request-end", "file-history-snapshot"]
)
def test_should_drop_an_entry_of_an_unkept_kind_when_the_slice_is_cut(kind):
    # Arrange
    entries = [_entry(kind, 10), _entry("user", 11)]

    # Act
    kept = kept_entries(entries, (Window(NOW, None),))

    # Assert
    assert [entry["type"] for entry in kept] == ["user"]


@pytest.mark.parametrize("kind", ["user", "assistant", "system"])
def test_should_keep_an_entry_of_a_kept_kind_when_it_sits_inside_the_window(kind):
    # Arrange
    entries = [_entry(kind, 10)]

    # Act
    kept = kept_entries(entries, (Window(NOW, None),))

    # Assert
    assert [entry["type"] for entry in kept] == [kind]


def test_should_flag_the_slice_and_keep_the_summary_when_a_boundary_is_kept():
    # Arrange
    entries = [
        _entry("user", 5),
        _entry("system", 10, subtype="compact_boundary", content="Conversation compacted"),
        _entry("user", 10, isCompactSummary=True, message={"content": "The summary"}),
        _entry("assistant", 12),
    ]

    # Act
    kept = kept_entries(entries, (Window(NOW, None),))

    # Assert
    assert (crosses_compaction(kept), len(kept)) == (True, 4)
    assert "The summary" in str(kept[2])


def test_should_keep_the_summary_outside_the_window_when_the_boundary_is_inside_it():
    # Arrange
    entries = [
        _entry("system", 10, subtype="compact_boundary"),
        _entry("user", -30, isCompactSummary=True, message={"content": "Before the Story"}),
    ]

    # Act
    kept = kept_entries(entries, (Window(NOW, None),))

    # Assert
    assert [entry.get("isCompactSummary") for entry in kept] == [None, True]


def test_should_answer_no_compaction_when_the_boundary_sits_outside_the_window():
    # Arrange
    entries = [_entry("system", -30, subtype="compact_boundary"), _entry("user", 5)]

    # Act
    kept = kept_entries(entries, (Window(NOW, None),))

    # Assert
    assert crosses_compaction(kept) is False


def test_should_name_every_tool_call_the_kept_assistant_turns_made():
    # Arrange
    entries = [
        _entry("assistant", 5, message={"content": [{"type": "tool_use", "id": "toolu_1"}]}),
        _entry("user", 6, message={"content": [{"type": "tool_result", "tool_use_id": "toolu_1"}]}),
        _entry("assistant", 7, message={"content": [{"type": "tool_use", "id": "toolu_2"}]}),
    ]

    # Act
    ids = started_tool_ids(entries)

    # Assert
    assert ids == frozenset({"toolu_1", "toolu_2"})


def test_should_read_no_tool_call_when_a_turn_has_no_message():
    # Arrange
    entries = [{"type": "assistant", "timestamp": NOW.isoformat()}]

    # Act
    ids = started_tool_ids(entries)

    # Assert
    assert ids == frozenset()
