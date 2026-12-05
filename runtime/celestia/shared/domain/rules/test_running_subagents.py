import json

import pytest

from celestia.shared.domain.rules.running_subagents import running_subagents


def _tool_use(identifier: str, name: str = "Agent") -> str:
    return json.dumps(
        {
            "type": "assistant",
            "message": {
                "content": [{"type": "tool_use", "id": identifier, "name": name}],
                "stop_reason": "tool_use",
            },
        }
    )


def _end_turn() -> str:
    return json.dumps(
        {
            "type": "assistant",
            "message": {"content": [{"type": "text", "text": "done"}], "stop_reason": "end_turn"},
        }
    )


def _tool_result(identifier: str) -> str:
    return json.dumps(
        {"type": "user", "message": {"content": [{"type": "tool_result", "tool_use_id": identifier}]}}
    )


@pytest.mark.parametrize("name", ["Agent", "Task"])
def test_should_count_a_subagent_start_that_has_no_result_yet(name):
    # Arrange
    lines = [_tool_use("t-1", name)]

    # Act
    count = running_subagents(lines)

    # Assert
    assert count == 1


def test_should_not_count_a_subagent_whose_result_arrived():
    # Arrange
    lines = [_tool_use("t-1"), _tool_result("t-1")]

    # Act
    count = running_subagents(lines)

    # Assert
    assert count == 0


def test_should_count_only_the_subagents_still_running_when_two_started_and_one_ended():
    # Arrange
    lines = [_tool_use("t-1"), _tool_use("t-2"), _tool_result("t-1")]

    # Act
    count = running_subagents(lines)

    # Assert
    assert count == 1


def test_should_not_count_a_start_from_an_earlier_turn_when_a_new_prompt_follows():
    # Arrange: a session killed mid-subagent resumes on the same transcript and writes a new prompt.
    lines = [
        _tool_use("t-1"),
        _end_turn(),
        json.dumps({"type": "user", "message": {"content": "carry on"}}),
    ]

    # Act
    count = running_subagents(lines)

    # Assert
    assert count == 0


def test_should_not_count_a_killed_resume_subagent_after_its_turn_ends():
    # Arrange: a killed session resumes on `[tool_use, wake prompt]`; its count falls when the turn ends.
    lines = [
        _tool_use("t-1"),
        json.dumps({"type": "user", "message": {"content": "carry on"}}),
        _end_turn(),
    ]

    # Act
    count = running_subagents(lines)

    # Assert
    assert count == 0


def test_should_keep_a_running_subagent_when_the_user_types_mid_turn():
    # Arrange: queued steering input is written while the subagent still runs.
    lines = [_tool_use("t-1"), json.dumps({"type": "user", "message": {"content": "carry on"}})]

    # Act
    count = running_subagents(lines)

    # Assert
    assert count == 1


def test_should_keep_a_running_subagent_when_a_system_reminder_arrives():
    # Arrange
    reminder = json.dumps(
        {
            "type": "user",
            "message": {"content": "<system-reminder>current time</system-reminder>"},
        }
    )
    lines = [_tool_use("t-1"), reminder]

    # Act
    count = running_subagents(lines)

    # Assert
    assert count == 1


def test_should_not_count_a_start_when_the_turn_ended_without_a_tool_call():
    # Arrange
    lines = [_tool_use("t-1"), _end_turn()]

    # Act
    count = running_subagents(lines)

    # Assert
    assert count == 0


def test_should_ignore_other_tools_and_a_half_written_line():
    # Arrange
    lines = [_tool_use("r-1", "Read"), '{"type": "assistant", "message": {', ""]

    # Act
    count = running_subagents(lines)

    # Assert
    assert count == 0
