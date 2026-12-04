"""Story 6.2: the Delivery Manager asks for the fix and reports it on the User's issue (FR-14).

`epics.md:1713-1726` makes the ask and the closing report the DM's acts; these tests read the
`## A problem the User filed` section of `skills/factory-delivery-manager/SKILL.md`.
"""

from pathlib import Path

from celestia.shared.files.repositories.po_skill_section import section

DM_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-delivery-manager" / "SKILL.md"
ISSUE = "## A problem the User filed"
RELEASE = "## Release report"
PARK = "## Park a waiting Story"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


def test_should_place_the_user_issue_section_after_the_release_report_and_before_park():
    # Arrange
    headings = [line for line in DM_SKILL.read_text(encoding="utf-8").splitlines() if line.startswith("## ")]

    # Act
    order = (headings.index(RELEASE), headings.index(ISSUE), headings.index(PARK))

    # Assert
    assert order[0] < order[1] < order[2]


def test_should_ask_the_po_for_one_fix_story_with_the_issue_details():
    # Arrange
    text = _prose(section(ISSUE, DM_SKILL))

    # Act
    asked = [
        phrase
        for phrase in ("`user-issue`", "`SendMessage`", "`kind: fix`", "the current work unit")
        if phrase not in text
    ]

    # Assert
    assert asked == []


def test_should_read_the_issue_body_in_text_when_the_dm_takes_a_user_issue():
    # Arrange
    text = _prose(section(ISSUE, DM_SKILL))

    # Act
    reads_text = "its `text` holds the body" in text and "the body in `text`" in text
    old_rule = "body excerpt" in text or "head of the body" in text

    # Assert
    assert reads_text is True
    assert old_rule is False


def test_should_keep_the_issue_number_suffix_exact_when_the_dm_asks():
    # Arrange
    text = _prose(section(ISSUE, DM_SKILL))

    # Act
    exact = "never reword it" in text and "`fix: <issue title> (#<n>)`" in text

    # Assert
    assert exact is True


def test_should_report_the_merge_on_the_issue_with_one_comment():
    # Arrange
    text = _prose(section(ISSUE, DM_SKILL))

    # Act
    report = (
        "`request-outcome`" in text
        and "`celestia comment`" in text
        and "`target` `issue`" in text
        and "how the User checks it on `staging`" in text
    )

    # Assert
    assert report is True


def test_should_leave_the_issue_open_for_the_user():
    # Arrange
    text = _prose(section(ISSUE, DM_SKILL))

    # Act
    leaves_open = "Leave closing to the User" in text and "Never close the issue" in text

    # Assert
    assert leaves_open is True
