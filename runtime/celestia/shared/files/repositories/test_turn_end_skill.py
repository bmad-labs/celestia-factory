"""Story 9.19: every Role skill says how a turn ends (AC 4)."""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

HEADING = "## End every turn with an outcome"
SKILLS = Path(__file__).resolve().parents[5] / "skills"
ROLES = (
    "architect",
    "delivery-manager",
    "dev",
    "operations-director",
    "po",
    "review-lead",
    "validator",
)


@pytest.mark.parametrize("role", ROLES)
def test_should_hold_the_turn_end_paragraph_when_a_role_skill_is_read(role):
    # Arrange
    target = SKILLS / f"factory-{role}" / "SKILL.md"

    # Act
    text = " ".join(section(HEADING, target).split())

    # Assert
    assert "Every turn ends with a step you chose" in text
    assert "`SendMessage` to the Agent who should act" in text
    for outcome in (
        "a run move",
        "a push",
        "a request",
        "a Help Request",
        "an Escalation",
        "a decision",
        "a handover",
        "a PR",
        "a comment",
        "an issue",
        "a holdout result",
        "a review verdict",
        "a wiki write",
    ):
        assert outcome in text
    assert 'celestia turn done --reason "<why>"` when nothing comes next' in text
    assert "Never ask the User in your pane; the User reads only GitHub." in text
    assert "Do not end a turn by saying you are waiting for someone you have not asked." in text
