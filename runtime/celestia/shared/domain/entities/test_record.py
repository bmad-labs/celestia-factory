import operator
import uuid
from datetime import UTC, datetime, timedelta, timezone

import pytest

from celestia.shared.domain.entities.record import Record

NOW = datetime(2026, 11, 2, 9, 0, 0, 123456, tzinfo=UTC)
SLEEP_FIELDS = {"from": "2026-11-01T23:10:00Z", "to": "2026-11-02T07:02:00Z", "seconds": 28320}


def test_should_mint_a_uuid7_and_a_utc_time_when_a_record_is_created():
    # Arrange
    local_now = NOW.astimezone(timezone(timedelta(hours=7)))

    # Act
    target = Record.create("runner", "runner.sleep", "runner:sleep:2026-11-01T23:10", SLEEP_FIELDS, local_now)

    # Assert
    assert uuid.UUID(target.id).version == 7
    assert target.time == "2026-11-02T09:00:00.123Z"
    assert dict(target.fields) == SLEEP_FIELDS


def test_should_give_a_flat_document_with_the_envelope_first_when_converted_to_a_dict():
    # Arrange
    target = Record.create("runner", "runner.sleep", "runner:sleep:2026-11-01T23:10", SLEEP_FIELDS, NOW)

    # Act
    document = target.to_dict()

    # Assert
    assert list(document) == ["id", "time", "agent", "kind", "request_id", "from", "to", "seconds"]
    assert Record.from_dict(document) == target


def test_should_refuse_a_field_change_when_a_record_exists():
    # Arrange
    target = Record.create("runner", "runner.sleep", "runner:sleep:2026-11-01T23:10", SLEEP_FIELDS, NOW)

    # Act
    act = lambda: operator.setitem(target.fields, "seconds", 1)

    # Assert
    with pytest.raises(TypeError):
        act()


@pytest.mark.parametrize(
    ("agent", "fields", "expected"),
    [
        ("runner", SLEEP_FIELDS, True),
        ("runner", {**SLEEP_FIELDS, "seconds": 61}, False),
        ("po", SLEEP_FIELDS, False),
    ],
)
def test_should_compare_every_field_but_id_and_time_when_content_is_compared(agent, fields, expected):
    # Arrange
    first = Record.create("runner", "runner.sleep", "runner:sleep:2026-11-01T23:10", SLEEP_FIELDS, NOW)
    target = Record.create(agent, "runner.sleep", "runner:sleep:2026-11-01T23:10", fields, NOW + timedelta(1))

    # Act
    same = target.same_content(first)

    # Assert
    assert same is expected
