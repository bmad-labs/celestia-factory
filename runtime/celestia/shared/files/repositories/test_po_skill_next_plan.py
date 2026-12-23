"""Story 6.5: the PO opens the next unit's Plan PR when the current unit's last Story is claimed (AD-20).

`epics.md:1765-1771` makes the look-ahead the PO's next plan and keeps a new Epic's Decision Record. These
tests read the `### The next unit's plan` section of `skills/factory-po/SKILL.md`.
"""

from pathlib import Path

from celestia.shared.files.repositories.po_skill_section import section

PO_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-po" / "SKILL.md"
SECTION = "### The next unit's plan"
APPROVAL = "### The User's approval of the plan"
BLUEPRINT = "### Blueprint changes"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


def test_should_put_the_look_ahead_after_the_plan_approval_and_before_blueprint_changes():
    # Arrange
    headings = [line for line in PO_SKILL.read_text(encoding="utf-8").splitlines() if line.startswith("### ")]

    # Act
    order = (headings.index(APPROVAL), headings.index(SECTION), headings.index(BLUEPRINT))

    # Assert
    assert order[0] < order[1] < order[2]


def test_should_open_the_next_units_plan_pr_when_the_last_story_is_claimed():
    # Arrange
    text = _prose(section(SECTION, PO_SKILL))

    # Act
    opens = all(
        phrase in text
        for phrase in (
            "last Story of a work unit moves to `claimed`",
            "the next unit's plan is due now",
            "open its draft Plan PR with the split question",
            "whose read-back and question the record covers after the answer",
            "`$CELESTIA_FILE_FACTORY_PLAN`",
        )
    )

    # Assert
    assert opens is True


def test_should_keep_the_decision_record_of_a_new_epic_before_any_claim():
    # Arrange
    text = _prose(section(SECTION, PO_SKILL))

    # Act
    keeps = all(
        phrase in text
        for phrase in (
            "A new Epic",
            "`celestia decision record`",
            "`subject: new-epic`",
            "`approved_by:`",
            "`CF413`",
        )
    )

    # Assert
    assert keeps is True


def test_should_not_wait_for_the_epic_end_when_the_notice_arrives():
    # Arrange
    text = _prose(section(SECTION, PO_SKILL))

    # Act
    proceeds = "Do not wait for the Retro PR, the Handover Note or the Epic restart." in text

    # Assert
    assert proceeds is True
