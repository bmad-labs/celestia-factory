"""AD-3: `SendMessage` takes a display name, while `channel post --to` takes fixed ids.

An Agent that puts `operations-director` into `SendMessage` reaches nobody: the runner answers "no Agent
has that display name" and the message is not recorded. Every Role skill must say which surface takes
which name.
"""

from pathlib import Path

import pytest

SKILLS = Path(__file__).resolve().parents[5] / "skills"
ROLES = ("po", "architect", "delivery-manager", "review-lead", "operations-director", "dev", "validator")
RULE = "SendMessage` takes a display name only"


def _prose(role: str) -> str:
    """The whole skill on one line, so a phrase is found wherever the text wraps."""
    return " ".join((SKILLS / f"factory-{role}" / "SKILL.md").read_text().split())


@pytest.mark.parametrize("role", ROLES)
def test_should_name_the_display_name_rule_when_a_role_skill_is_read(role):
    # Arrange
    text = _prose(role)

    # Act
    found = RULE in text

    # Assert
    assert found
    assert "never a fixed id" in text
    assert "`celestia channel post --to` takes fixed ids" in text
