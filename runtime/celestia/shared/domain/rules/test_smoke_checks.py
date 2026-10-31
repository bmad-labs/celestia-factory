import json

from celestia.shared.domain.rules.smoke_checks import (
    REDACTED,
    cost_is_cumulative,
    failure_message,
    field_names,
    first_failure,
    pre_trust_key_name,
    redact,
    status_line_costs,
    user_turns,
)
from celestia.shared.domain.types.smoke_check import (
    CHECKS,
    FILE_CHANGED_WAKE,
    PRE_TOOL_USE_DENY,
    SmokeResult,
)

DOORBELL = "[factory-wake id=w-1] New work is waiting. Run `celestia inbox`. Do not reply to this message."


def test_should_replace_a_secret_looking_key_whatever_its_nesting_when_a_document_is_redacted():
    # Arrange
    document = {
        "session_id": "6f1c2d3e",
        "env": {"ANTHROPIC_API_KEY": "sk-ant-abcdefgh", "FACTORY_ROLE": "po"},
        "hooks": [{"auth_token": "abc"}],
    }
    target = redact

    # Act
    result = target(document)

    # Assert
    assert result["session_id"] == "6f1c2d3e"
    assert result["env"]["ANTHROPIC_API_KEY"] == REDACTED
    assert result["env"]["FACTORY_ROLE"] == "po"
    assert result["hooks"] == [{"auth_token": REDACTED}]


def test_should_replace_a_token_shaped_value_when_its_key_looks_harmless():
    # Arrange
    document = {"note": "sk-ant-api03-aaaaaaaaaaaaaaaaaaaa", "path": "/tmp/bell"}
    target = redact

    # Act
    result = target(document)

    # Assert
    assert result == {"note": REDACTED, "path": "/tmp/bell"}


def test_should_list_every_field_name_including_one_nested_level_when_an_input_is_logged():
    # Arrange
    document = {"session_id": "s", "tool_input": {"file_path": "/p", "command": "cat"}, "error": "x"}
    target = field_names

    # Act
    result = target(document)

    # Assert
    assert result == ["error", "session_id", "tool_input", "tool_input.command", "tool_input.file_path"]


def test_should_answer_no_field_when_the_input_is_not_an_object():
    # Arrange
    document = "not an object"

    # Act
    result = field_names(document)

    # Assert
    assert result == []


def test_should_name_the_check_and_its_detail_when_the_failure_message_is_built():
    # Arrange
    result = SmokeResult(PRE_TOOL_USE_DENY, False, "the denied Bash command still created its file")

    # Act
    message = failure_message("2.1.308", result)

    # Assert
    assert message == (
        "The Claude Code 2.1.308 smoke test failed at pre-tool-use-deny "
        "(a PreToolUse deny cancels the tool call): the denied Bash command still created its file. "
        "The Agents stay on the version they run."
    )


def test_should_return_the_first_failed_result_when_some_checks_failed():
    # Arrange
    results = [
        SmokeResult(CHECKS[0], True, "ok"),
        SmokeResult(CHECKS[1], False, "boom"),
        SmokeResult(CHECKS[2], False, "later boom"),
    ]
    target = first_failure

    # Act
    result = target(results)

    # Assert
    assert result is not None
    assert result.detail == "boom"


def test_should_answer_nothing_when_every_check_passed():
    # Arrange
    results = [SmokeResult(check, True, "ok") for check in CHECKS]

    # Act
    result = first_failure(results)

    # Assert
    assert result is None


def test_should_read_the_cumulative_cost_of_every_reading_when_the_status_line_ran_twice():
    # Arrange
    lines = [
        json.dumps({"session_id": "s", "cost": {"total_cost_usd": 0.01}}),
        "not json",
        json.dumps({"session_id": "s"}),
        json.dumps({"session_id": "s", "cost": {"total_cost_usd": 0.03}}),
    ]
    target = status_line_costs

    # Act
    result = target(lines)

    # Assert
    assert result == [0.01, 0.03]


def test_should_call_a_cost_cumulative_when_it_grows_across_two_readings():
    # Arrange
    costs = [0.01, 0.01, 0.03]

    # Act
    result = cost_is_cumulative(costs)

    # Assert
    assert result is True


def test_should_refuse_a_cost_that_drops_or_stayed_zero_when_it_is_judged():
    # Arrange
    dropped = [0.05, 0.01]
    zero = [0.0, 0.0]
    one = [0.02]

    # Act
    results = (cost_is_cumulative(dropped), cost_is_cumulative(zero), cost_is_cumulative(one))

    # Assert
    assert results == (False, False, False)


def test_should_count_a_user_turn_only_when_its_text_carries_the_line():
    # Arrange
    lines = [
        json.dumps({"type": "user", "message": {"role": "user", "content": DOORBELL}}),
        json.dumps(
            {"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": "other"}]}}
        ),
        json.dumps({"type": "assistant", "message": {"content": DOORBELL}}),
    ]
    target = user_turns

    # Act
    result = target(lines, DOORBELL)

    # Assert
    assert result == 1


def test_should_read_a_user_turn_from_a_content_block_list_when_the_socket_line_landed():
    # Arrange
    lines = [
        json.dumps(
            {"type": "user", "message": {"role": "user", "content": [{"type": "text", "text": DOORBELL}]}}
        )
    ]

    # Act
    result = user_turns(lines, DOORBELL)

    # Assert
    assert result == 1


def test_should_name_the_pre_trust_key_with_the_folder_when_it_is_reported():
    # Arrange
    cwd = "/home/.celestia/acme-shop/work/po"

    # Act
    result = pre_trust_key_name(cwd)

    # Assert
    assert result == 'projects["/home/.celestia/acme-shop/work/po"].hasTrustDialogAccepted'


def test_should_order_the_wake_checks_after_the_socket_and_end_with_the_status_check():
    # Arrange
    target = [check.id for check in CHECKS]

    # Act
    ids = target

    # Assert
    assert ids.index("file-changed-wake") > ids.index("messaging-socket")
    assert ids[-1] == "agent-statuses"
    assert FILE_CHANGED_WAKE.id in ids
