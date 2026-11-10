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
FIXED_SOURCE = "active Term Set"
LAB_RECORD = "lab.created"
FIXED_IDS = "`.factory/contacts.json` lists fixed ids"
CLAIMS_FILE_NAMES = (
    "contacts.json` lists the name",
    "contacts.json` lists a name",
    "contacts.json` lists names",
)
LAB_ROLES = ("dev", "validator")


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


def test_should_name_where_a_display_name_comes_from_when_every_role_skill_is_read():
    # Arrange
    prose = {role: _prose(role) for role in ROLES}

    # Act
    without_fixed_source = [role for role, text in prose.items() if FIXED_SOURCE not in text]
    without_lab_record = [role for role in LAB_ROLES if LAB_RECORD not in prose[role]]
    without_fixed_ids = [role for role, text in prose.items() if FIXED_IDS not in text]
    claiming_names = [
        role for role, text in prose.items() if any(claim in text for claim in CLAIMS_FILE_NAMES)
    ]

    # Assert
    assert without_fixed_source == [], f"no active Term Set source: {without_fixed_source}"
    assert without_lab_record == [], f"no lab.created source: {without_lab_record}"
    assert without_fixed_ids == [], f"no fixed-id sentence: {without_fixed_ids}"
    assert claiming_names == [], f"claims the contacts file lists names: {claiming_names}"
