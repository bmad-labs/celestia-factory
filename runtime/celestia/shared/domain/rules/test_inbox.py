from datetime import UTC, datetime, timedelta
from typing import Any

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.inbox import (
    is_stale_shutdown,
    latest_session_start,
    notice,
    summary,
    unacked,
)

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
RESUMED = "be58a1b2-c3d4-4e5f-8a9b-0c1d2e3f4a5b"
EARLIER = "96ba0c1d-2e3f-4a5b-8c6d-7e8f9a0b1c2d"


def _item(request_id: str, summary: str = "Work waits") -> Record:
    fields: dict[str, Any] = {
        "to": "lab-1-dev",
        "item": "help",
        "ref": "0199a6f0-0700-7000-8000-000000000700",
        "summary": summary,
    }
    return Record.create("lab-1-validator", "inbox.item", request_id, fields, NOW)


def _acked(request_id: str, *ids: str) -> Record:
    return Record.create("lab-1-dev", "inbox.acked", request_id, {"items": list(ids)}, NOW)


def test_should_return_every_item_when_none_was_acked():
    # Arrange
    items = [_item("a"), _item("b")]

    # Act
    result = unacked(items)

    # Assert
    assert result == items


def test_should_drop_the_items_an_ack_names_when_one_was_written():
    # Arrange
    first, second = _item("a"), _item("b")

    # Act
    result = unacked([first, second, _acked("ack", first.id)])

    # Assert
    assert result == [second]


def test_should_return_nothing_when_every_item_was_acked():
    # Arrange
    first, second = _item("a"), _item("b")

    # Act
    result = unacked([first, _acked("ack", first.id, second.id), second])

    # Assert
    assert result == []


def test_should_ignore_other_kinds_and_bad_ack_ids_when_the_log_is_read():
    # Arrange
    item = _item("a")
    other = Record.create("runner", "session.started", "s", {}, NOW)
    bad_ack = _acked("ack-bad", 7)

    # Act
    result = unacked([item, other, bad_ack])

    # Assert
    assert result == [item]


def test_should_collapse_and_cut_a_summary_when_the_words_are_long():
    # Arrange
    target = summary

    # Act
    line = target("a  b\nc " + "x" * 300)

    # Assert
    assert line.startswith("a b c ")
    assert len(line) == 200


def _started(session_id: str, when: datetime) -> Record:
    return Record.create(
        "runner", "session.started", f"runner:session:{session_id}", {"session_id": session_id}, when
    )


def _notice(session_id: str | None, when: datetime) -> Record:
    fields: dict[str, Any] = {
        "to": "review-lead",
        "item": "notice",
        "ref": "control.json",
        "summary": "Stopping.",
    }
    if session_id is not None:
        fields["session_id"] = session_id
    return Record.create("runner", "inbox.item", f"runner:notice:{when.isoformat()}", fields, when)


def test_should_answer_the_newest_start_of_the_session_when_it_started_more_than_once():
    # Arrange
    records = [
        _started(RESUMED, NOW - timedelta(hours=1)),
        _started(RESUMED, NOW),
        _started(EARLIER, NOW + timedelta(hours=1)),
    ]

    # Act
    latest = latest_session_start(records, RESUMED)

    # Assert
    assert latest == NOW


def test_should_answer_no_start_when_the_session_has_no_record():
    # Arrange
    records = [_started(EARLIER, NOW)]

    # Act
    latest = latest_session_start(records, RESUMED)

    # Assert
    assert latest is None


def test_should_hide_a_notice_for_another_session_when_the_caller_resumed():
    # Arrange
    item = _notice(EARLIER, NOW + timedelta(hours=1))

    # Act
    stale = is_stale_shutdown(item, RESUMED, NOW)

    # Assert
    assert stale is True


def test_should_hide_a_notice_before_the_latest_start_when_the_session_id_is_the_same():
    # Arrange
    item = _notice(RESUMED, NOW - timedelta(minutes=1))

    # Act
    stale = is_stale_shutdown(item, RESUMED, NOW)

    # Assert
    assert stale is True


def test_should_keep_a_notice_after_the_latest_start_when_the_session_id_is_the_same():
    # Arrange
    item = _notice(RESUMED, NOW + timedelta(minutes=1))

    # Act
    stale = is_stale_shutdown(item, RESUMED, NOW)

    # Assert
    assert stale is False


def test_should_keep_a_notice_with_no_session_id_when_the_caller_resumed():
    # Arrange
    item = _notice(None, NOW - timedelta(minutes=1))

    # Act
    stale = is_stale_shutdown(item, RESUMED, NOW)

    # Assert
    assert stale is False


def test_should_put_the_session_id_in_a_notice_only_when_one_is_given():
    # Arrange
    with_session = notice("po", "runner:notice:stop", "control.json", "Stopping.", NOW, session_id=RESUMED)
    without = notice("po", "runner:notice:pause", "control.json", "Pausing.", NOW)

    # Act
    named = with_session.fields.get("session_id")
    unnamed = "session_id" in without.fields

    # Assert
    assert (named, unnamed) == (RESUMED, False)
