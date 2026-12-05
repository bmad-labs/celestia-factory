from datetime import UTC, datetime, timedelta

import pytest

from celestia.shared.domain.rules import status_line

NOW = datetime(2026, 11, 2, 9, 12, 30, tzinfo=UTC)
RESET = datetime(2026, 11, 2, 14, 0, tzinfo=UTC)
STATUS_LINE = {
    "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    "model": {"id": "claude-sonnet-5-5", "display_name": "Sonnet 5.5"},
    "cost": {"total_cost_usd": 3.41, "total_duration_ms": 1000},
    "context_window": {
        "used_percentage": 22,
        "current_usage": {
            "input_tokens": 50000,
            "output_tokens": 900,
            "cache_creation_input_tokens": 40000,
            "cache_read_input_tokens": 20000,
        },
    },
    "rate_limits": {
        "five_hour": {"used_percentage": 37.5, "resets_at": int(RESET.timestamp())},
        "seven_day": {"used_percentage": 41.2, "resets_at": int((RESET + timedelta(days=4)).timestamp())},
    },
    "prompt_cache": {"cache_write_tokens": 18200, "recache_tokens_if_cold": 900},
}


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ('{"session_id": "s"}', {"session_id": "s"}),
        ("[]", None),
        ("not json", None),
        ("", None),
        ("{", None),
    ],
)
def test_should_read_one_object_when_the_input_is_parsed(text, expected):
    # Arrange
    target = status_line.parse

    # Act
    result = target(text)

    # Assert
    assert result == expected


def test_should_map_every_field_when_the_status_line_document_is_read():
    # Arrange
    document = dict(STATUS_LINE)

    # Act
    result = status_line.reading_of(document, NOW)

    # Assert
    assert result.session_id == "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
    assert result.cost_usd == 3.41
    assert result.model == "claude-sonnet-5-5"
    assert result.context_tokens == 110000
    assert result.context_used_pct == 22.0
    assert result.five_hour.used_pct == 37.5
    assert result.five_hour.resets_at == RESET
    assert result.seven_day.used_pct == 41.2
    assert result.cache_write_tokens == 18200
    assert result.recache_tokens_if_cold == 900
    assert result.written_at == NOW


def test_should_keep_only_the_required_fields_when_the_status_line_has_no_limits_or_cache():
    # Arrange
    document = {
        "session_id": "6f1c2d3e",
        "cost": {"total_cost_usd": 0},
    }

    # Act
    result = status_line.reading_of(document, NOW).to_document()

    # Assert
    assert result == {"session_id": "6f1c2d3e", "cost_usd": 0.0, "written_at": "2026-11-02T09:12:30Z"}


def test_should_take_a_model_given_as_a_plain_string_when_the_status_line_sends_one():
    # Arrange
    document = {"session_id": "6f1c2d3e", "cost": {"total_cost_usd": 1}, "model": "claude-opus-5-5"}

    # Act
    result = status_line.reading_of(document, NOW).model

    # Assert
    assert result == "claude-opus-5-5"


@pytest.mark.parametrize(
    "document",
    [
        {"cost": {"total_cost_usd": 1}},
        {"session_id": "", "cost": {"total_cost_usd": 1}},
        {"session_id": "6f1c2d3e"},
        {"session_id": "6f1c2d3e", "cost": {"total_cost_usd": -1}},
        {"session_id": "6f1c2d3e", "cost": {"total_cost_usd": "1"}},
    ],
)
def test_should_refuse_the_reading_when_the_document_names_no_session_or_no_cost(document):
    # Arrange
    given = document

    # Act
    result = status_line.reading_of(given, NOW)

    # Assert
    assert result is None


def test_should_give_no_window_when_the_plan_limit_has_no_reset():
    # Arrange
    document = {
        "session_id": "6f1c2d3e",
        "cost": {"total_cost_usd": 1},
        "rate_limits": {"five_hour": {"used_percentage": 37.5}},
    }

    # Act
    result = status_line.reading_of(document, NOW)

    # Assert
    assert result.five_hour is None


def test_should_read_the_effort_level_when_the_status_line_reports_one():
    # Arrange
    document = {"effort": {"level": "high"}}

    # Act
    result = status_line.effort_of(document)

    # Assert
    assert result == "high"


@pytest.mark.parametrize("document", [{}, {"effort": {}}, {"effort": {"level": ""}}, {"effort": "high"}])
def test_should_answer_no_effort_when_the_status_line_reports_none(document):
    # Arrange
    given = document

    # Act
    result = status_line.effort_of(given)

    # Assert
    assert result is None
