from datetime import UTC, datetime
from typing import Any

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.inbox import summary, unacked

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)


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
