"""AD-3: `SendMessage` takes a display name, while `channel post --to` takes fixed ids.

An Agent that puts `operations-director` into `SendMessage` reaches nobody: the runner answers "no Agent
has that display name" and the message is not recorded. Every Role skill must say which surface takes
which name.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

SKILLS = Path(__file__).resolve().parents[5] / "skills"
ROLES = ("po", "architect", "delivery-manager", "review-lead", "operations-director", "dev", "validator")
RULE = "SendMessage` takes a display name only"
LAB_ROLES = ("dev", "validator")
OLD_CLAIM = "the name `.factory/contacts.json` lists"
# The two classes read the same clause today; each may be reworded alone, so each owns its constant here.
FIXED_CLAUSE = (
    "`SendMessage` takes a display name only, never a fixed id: "
    "`$FACTORY_HOME/gate/state/.factory/contacts.json` lists fixed ids, "
    "and the display name for one comes from the active Term Set that Boot step 4 tells you to read, "
    "with its pronouns beside it. "
    "A Lab Agent's display name is generated per Lab instead: read it from that Lab's `lab.created` "
    "record, where the Dev's is `dev_name` with `dev_pronouns` and the Validator's is `validator_name` "
    "with `validator_pronouns`. "
    "Address an Agent as `Name (pronouns)`, and use the User's Term Set entry for the User's pronouns, "
    "or `they/them` when it holds none. "
    "`celestia channel post --to` takes fixed ids; `SendMessage` does not."
)
LAB_CLAUSE = (
    "`SendMessage` takes a display name only, never a fixed id: "
    "`$FACTORY_HOME/gate/state/.factory/contacts.json` lists fixed ids, "
    "and the display name for one comes from the active Term Set that Boot step 4 tells you to read, "
    "with its pronouns beside it. "
    "A Lab Agent's display name is generated per Lab instead: read it from that Lab's `lab.created` "
    "record, where the Dev's is `dev_name` with `dev_pronouns` and the Validator's is `validator_name` "
    "with `validator_pronouns`. "
    "Address an Agent as `Name (pronouns)`, and use the User's Term Set entry for the User's pronouns, "
    "or `they/them` when it holds none. "
    "`celestia channel post --to` takes fixed ids; `SendMessage` does not."
)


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


@pytest.mark.parametrize("role", ROLES)
def test_should_read_pronouns_with_the_names_when_a_role_skill_is_read(role):
    # Arrange
    text = _prose(role)
    expected = (
        "Address an Agent as `Name (pronouns)`",
        "use the User's Term Set entry for the User's pronouns, or `they/them` when it holds none",
    )

    # Act
    missing = [wording for wording in expected if wording not in text]

    # Assert
    assert missing == []


def test_should_ask_for_pronouns_when_the_dm_reads_the_labs_section():
    # Arrange
    labs = " ".join(section("## Labs", SKILLS / "factory-delivery-manager" / "SKILL.md").split())
    expected = (
        "generate three names and the two Agents' pronouns",
        "`{name, pronouns}`",
        "a bare name reads `they/them`",
    )

    # Act
    missing = [wording for wording in expected if wording not in labs]

    # Assert
    assert missing == []


def test_should_contain_the_clause_for_its_class_when_every_role_skill_is_read():
    # Arrange
    prose = {role: _prose(role) for role in ROLES}

    # Act
    without_clause = [
        role
        for role, text in prose.items()
        if (LAB_CLAUSE if role in LAB_ROLES else FIXED_CLAUSE) not in text
    ]
    with_old_claim = [role for role, text in prose.items() if OLD_CLAIM in text]

    # Assert
    assert without_clause == [], f"clause does not match for: {without_clause}"
    assert with_old_claim == [], f"old claim still present in: {with_old_claim}"
