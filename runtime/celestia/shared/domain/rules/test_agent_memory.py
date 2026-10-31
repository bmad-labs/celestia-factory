from datetime import UTC, datetime, timedelta

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.agent_memory import active_notes

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
AGENT = "review-lead"


def _added(sequence: int, **fields) -> Record:
    return Record.create(
        AGENT,
        "memory.added",
        f"{AGENT}:memory:{sequence:04d}",
        {"topic": f"topic {sequence}", "text": f"note {sequence}", **fields},
        NOW + timedelta(minutes=sequence),
    )


def _retired(sequence: int, retires: str) -> Record:
    return Record.create(
        AGENT,
        "memory.retired",
        f"{AGENT}:memory:9{sequence:03d}",
        {"retires": retires, "reason": "no longer holds"},
        NOW + timedelta(minutes=100 + sequence),
    )


def test_should_read_the_newest_note_first_when_the_memory_is_active():
    # Arrange
    log = [_added(1), _added(2), _added(3)]

    # Act
    notes = active_notes(log)

    # Assert
    assert [note.fields["text"] for note in notes] == ["note 3", "note 2", "note 1"]


def test_should_drop_a_note_when_a_later_record_retires_it():
    # Arrange
    first, second = _added(1), _added(2)
    log = [first, second, _retired(1, first.id)]

    # Act
    notes = active_notes(log)

    # Assert
    assert [note.id for note in notes] == [second.id]


def test_should_ignore_a_retirement_of_an_unknown_note_when_it_is_read():
    # Arrange
    log = [_added(1), _retired(1, "0199a6f0-9999-7000-8000-000000000999")]

    # Act
    notes = active_notes(log)

    # Assert
    assert len(notes) == 1


def test_should_skip_the_writes_of_other_kinds_when_the_memory_is_read():
    # Arrange
    log = [
        Record.create(AGENT, "diary.journal", f"{AGENT}:diary:0001", {"text": "a step"}, NOW),
        _added(1),
    ]

    # Act
    notes = active_notes(log)

    # Assert
    assert [note.kind for note in notes] == ["memory.added"]


def test_should_skip_a_note_with_no_topic_when_it_is_read():
    # Arrange
    log = [
        Record.create(AGENT, "memory.added", f"{AGENT}:memory:0001", {"text": "no topic"}, NOW),
        _added(2),
    ]

    # Act
    notes = active_notes(log)

    # Assert
    assert [note.fields["topic"] for note in notes] == ["topic 2"]


def test_should_answer_no_note_when_the_log_is_empty():
    # Arrange
    log = []

    # Act
    notes = active_notes(log)

    # Assert
    assert notes == []
