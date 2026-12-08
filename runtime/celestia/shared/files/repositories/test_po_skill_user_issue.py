"""Story 6.2: the PO adds the User's problem as a `kind: fix` Story by Plan PR (FR-14).

`epics.md:1719-1722` makes one fix Story inside the current work unit the PO's write; these tests read
the `### Fix Stories first` section of `skills/factory-po/SKILL.md`, where the User's issue is the
second source of a fix Story.
"""

from pathlib import Path

from celestia.shared.files.repositories.po_skill_section import section

PO_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-po" / "SKILL.md"
SECTION = "### Fix Stories first"
PLAN = "### The Plan PR"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


def test_should_keep_the_fix_section_between_setup_and_the_plan_pr():
    # Arrange
    headings = [line for line in PO_SKILL.read_text(encoding="utf-8").splitlines() if line.startswith("### ")]

    # Act
    order = (headings.index(SECTION), headings.index(PLAN))

    # Assert
    assert order[0] < order[1]


def test_should_add_one_fix_story_mid_unit_after_the_setup_stories():
    # Arrange
    text = _prose(section(SECTION, PO_SKILL))

    # Act
    adds = all(
        phrase in text
        for phrase in (
            "`kind: fix`",
            "the current work unit",
            "naming that unit's Setup Stories",
            "`touches`",
        )
    )

    # Assert
    assert adds is True


def test_should_title_the_story_with_the_issue_number_suffix_the_dm_reads():
    # Arrange
    text = _prose(section(SECTION, PO_SKILL))

    # Act
    titled = "`fix: <issue title> (#<n>)`" in text and "never reword or move it" in text

    # Assert
    assert titled is True


def test_should_name_the_issue_in_the_plan_pr_and_write_no_closing_keyword():
    # Arrange
    text = _prose(section(SECTION, PO_SKILL))

    # Act
    names = "its body names the issue number" in text and "`Closes #<n>`" in text

    # Assert
    assert names is True


def test_should_never_close_the_users_issue():
    # Arrange
    text = _prose(section(SECTION, PO_SKILL))

    # Act
    leaves_open = "Never close the User's issue" in text

    # Assert
    assert leaves_open is True
