from datetime import UTC, datetime, timedelta

from celestia.shared.domain.entities.escalation import Escalation
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.escalation_status import EscalationStatus
from celestia.shared.domain.types.awake_duration import AwakeDuration

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
DEADLINE = "2026-11-03T09:00:00Z"
FIELDS = {
    "issue": 57,
    "escalation_kind": "rescue",
    "question": "Should a locked account unlock by itself?",
    "context": "PR 42 failed review 5 times.",
    "options": ["Unlock after 15 minutes", "Admin unlocks only"],
    "recommendation": "Unlock after 15 minutes",
    "default": "Story 1-2 waits",
    "default_safe": True,
    "deadline": DEADLINE,
}


def _opened(**fields) -> Record:
    return Record.create(
        "delivery-manager", "escalation.opened", "delivery-manager:escalation:1-2", {**FIELDS, **fields}, NOW
    )


def _later(kind: str, **fields) -> Record:
    return Record.create("runner", kind, f"runner:escalation:{kind}", fields, NOW)


def test_should_read_the_question_and_the_safe_default_when_the_opening_record_is_read():
    # Arrange
    opened = _opened(story_id="1-2", pr=42, help_id="0199a6f0-0100-7000-8000-000000000100")

    # Act
    escalation = Escalation.of(opened)

    # Assert
    assert escalation.id == opened.id
    assert escalation.opener == "delivery-manager"
    assert (escalation.issue, escalation.escalation_kind) == (57, "rescue")
    assert escalation.options == ("Unlock after 15 minutes", "Admin unlocks only")
    assert escalation.default_safe is True
    assert escalation.deadline == datetime(2026, 11, 3, 9, 0, tzinfo=UTC)
    assert (escalation.story_id, escalation.pr, escalation.help_id) == (
        "1-2",
        42,
        "0199a6f0-0100-7000-8000-000000000100",
    )


def test_should_answer_open_when_no_answer_or_close_came():
    # Arrange
    target = Escalation.of(_opened())

    # Act
    status = target.status

    # Assert
    assert status is EscalationStatus.OPEN
    assert target.is_open


def test_should_answer_closed_before_answered_and_default_used_when_every_record_came():
    # Arrange
    answer = _later("escalation.answered", escalation_id="x", decision_id="d")
    used = _later("escalation.default-used", escalation_id="x", default="Story 1-2 waits", awake_hours=24.0)
    closed = _later("escalation.closed", escalation_id="x", outcome="Done")

    # Act
    statuses = [
        Escalation.of(_opened(), answer=answer).status,
        Escalation.of(_opened(), default_used=used).status,
        Escalation.of(_opened(), answer=answer, closed=closed).status,
    ]

    # Assert
    assert statuses == [
        EscalationStatus.ANSWERED,
        EscalationStatus.DEFAULT_USED,
        EscalationStatus.CLOSED,
    ]


def test_should_be_watched_when_the_escalation_is_answered():
    # Arrange
    answer = _later("escalation.answered", escalation_id="x", decision_id="d")

    # Act
    target = Escalation.of(_opened(), answer=answer)

    # Assert
    assert target.is_watched
    assert not target.is_open


def test_should_be_watched_when_the_default_was_used():
    # Arrange
    used = _later("escalation.default-used", escalation_id="x", default="Story 1-2 waits", awake_hours=24.0)

    # Act
    target = Escalation.of(_opened(), default_used=used)

    # Assert
    assert target.is_watched
    assert not target.is_open


def test_should_not_be_watched_when_the_escalation_is_closed():
    # Arrange
    closed = _later("escalation.closed", escalation_id="x", outcome="Done")

    # Act
    target = Escalation.of(_opened(), closed=closed)

    # Assert
    assert not target.is_watched


def test_should_expire_when_a_whole_awake_day_passed():
    # Arrange
    target = Escalation.of(_opened())

    # Act
    expired = target.deadline_expired(AwakeDuration(24 * 3600))

    # Assert
    assert expired


def test_should_keep_the_deadline_when_the_mac_slept_through_it():
    # Arrange
    target = Escalation.of(_opened())

    # Act
    expired = target.deadline_expired(AwakeDuration(6 * 3600))

    # Assert
    assert not expired


def test_should_never_expire_when_the_record_names_no_deadline():
    # Arrange
    target = Escalation.of(_opened(deadline="not a date"))

    # Act
    expired = target.deadline_expired(AwakeDuration(timedelta(days=30).total_seconds()))

    # Assert
    assert not expired
