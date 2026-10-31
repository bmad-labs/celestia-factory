import json
from datetime import UTC, datetime

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.rules.record_read import (
    DEFAULT_PAGE_SIZE,
    OUTPUT_TOKEN_CAP,
    estimate_tokens,
    fit,
    matches,
)

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)


def _record(sequence: int, length: int = 30, **fields) -> Record:
    """One `diary.journal` record whose text has `length` characters."""
    return Record.create(
        "lab-1-dev",
        "diary.journal",
        f"lab-1-dev:diary:{sequence:04d}",
        {"text": "x" * length, **fields},
        NOW,
    )


def test_should_count_three_characters_per_token_when_one_record_is_measured():
    # Arrange
    record = _record(1, length=300)
    characters = len(json.dumps(record.to_dict(), separators=(",", ":")))

    # Act
    tokens = estimate_tokens([record])

    # Assert
    assert tokens == -(-characters // 3)


def test_should_keep_the_newest_records_when_the_page_is_over_the_cap():
    # Arrange
    page = [_record(sequence, length=30_000) for sequence in range(1, DEFAULT_PAGE_SIZE + 1)]

    # Act
    kept, stopped = fit(page)

    # Assert
    assert stopped is True
    assert 0 < len(kept) < len(page)
    assert kept[0] is page[0]
    assert estimate_tokens(kept) <= OUTPUT_TOKEN_CAP


def test_should_keep_the_page_whole_when_it_fits_the_cap():
    # Arrange
    page = [_record(sequence) for sequence in range(1, 4)]

    # Act
    kept, stopped = fit(page)

    # Assert
    assert (len(kept), stopped) == (3, False)


def test_should_keep_one_record_when_it_alone_is_over_the_cap():
    # Arrange
    page = [_record(1, length=200_000)]

    # Act
    kept, stopped = fit(page)

    # Assert
    assert (len(kept), stopped) == (1, False)


def test_should_find_the_text_when_a_payload_field_holds_it():
    # Arrange
    record = _record(1, text="The login form must lock after 5 failed tries")

    # Act
    found = matches(record, "LOGIN FORM")

    # Assert
    assert found is True


def test_should_not_find_the_text_when_only_the_envelope_holds_it():
    # Arrange
    record = _record(1, text="unrelated")

    # Act
    found = matches(record, "lab-1-dev")

    # Assert
    assert found is False


def test_should_find_the_text_when_a_ref_holds_it():
    # Arrange
    record = _record(1, refs=["docs/login.md"])

    # Act
    found = matches(record, "login.md")

    # Assert
    assert found is True


def test_should_not_find_anything_when_no_payload_field_holds_the_query():
    # Arrange
    record = _record(1, text="The login form must lock")

    # Act
    found = matches(record, "nothing like this")

    # Assert
    assert found is False
