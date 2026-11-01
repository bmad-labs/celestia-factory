from datetime import UTC, datetime, timedelta

import pytest

from celestia.shared.domain.entities.control import ControlState
from celestia.shared.domain.rules.send_keys_gate import may_type_keys

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
PROMPT = "❯ "


@pytest.mark.parametrize(
    ("control", "activity", "in_mode", "prompt", "expected"),
    [
        (ControlState(), None, False, PROMPT, True),
        (ControlState(holds=frozenset({"po"})), None, False, PROMPT, False),
        (ControlState(), NOW - timedelta(minutes=4), False, PROMPT, False),
        (ControlState(), NOW - timedelta(minutes=5), False, PROMPT, True),
        (ControlState(), None, True, PROMPT, False),
        (ControlState(), None, False, "❯ a draft", False),
        (ControlState(), None, False, "", False),
    ],
    ids=["clear", "held", "typed-recently", "quiet", "scrolling", "draft", "unreadable-pane"],
)
def test_should_allow_the_keys_only_when_all_four_gates_are_open(
    control, activity, in_mode, prompt, expected
):
    # Arrange
    agent_id = "po"

    # Act
    result = may_type_keys(control, agent_id, NOW, activity, in_mode, prompt)

    # Assert
    assert result is expected
