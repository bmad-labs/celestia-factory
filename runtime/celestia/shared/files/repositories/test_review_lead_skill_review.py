"""Story 5.2: the Review Lead reviews each PR with fresh eyes (FR-9, AD-21).

`epics.md:1502-1507` puts the fresh subagent, its packet and the two things it judges in the Role's own
text, so these tests read `skills/factory-review-lead/SKILL.md` and assert one clause per acceptance point.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

REVIEW_LEAD_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-review-lead" / "SKILL.md"
SECTION = "## Review a Story PR"
BEFORE = "## Lab work you can read"
AFTER = "## Ask for help"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "`celestia run set`",
        "`to: reviewing`",
        "`sha`",
        "`CF304`",
        "`data.review_packet`",
        "`blueprint_refs`",
        "`git diff origin/staging...<sha>`",
        "one fresh reviewer subagent for each PR SHA",
        "Never reuse a subagent",
        "Give it the packet, the Story, its plan entry, its `blueprint_refs` sections and the diff, and nothing else",
        "every changed file and every changed line",
        "**Blueprint fit.**",
        "**Maintainability.**",
        "Behavior is not the reviewer's call",
        "stops at the first problem",
        "Holdout Scenario text",
        "Lab Diary",
        "Lab note",
    ],
)
def test_should_name_the_clause_when_the_review_lead_reads_the_review_section(wording):
    # Arrange
    prose = _prose(section(SECTION, REVIEW_LEAD_SKILL))

    # Act
    missing = wording not in prose

    # Assert
    assert missing is False


def test_should_give_the_reviewer_the_plan_entry_when_a_story_pr_is_reviewed():
    # Arrange
    prose = _prose(section(SECTION, REVIEW_LEAD_SKILL))

    # Act
    missing = [
        wording
        for wording in (
            '`git show "origin/staging:$CELESTIA_IMPLEMENTATION_ARTIFACTS/$CELESTIA_FILE_FACTORY_PLAN"`',
            "`touches`",
            "`dependencies`",
            "`blueprint_refs`",
        )
        if wording not in prose
    ]

    # Assert
    assert missing == []


def test_should_name_a_path_outside_touches_as_a_finding_when_the_skill_briefs_the_reviewer():
    # Arrange
    prose = _prose(section(SECTION, REVIEW_LEAD_SKILL))

    # Act
    sentences = (
        "A changed path outside `touches` is a finding.",
        "an empty `touches` is not a finding",
        "A package that the plan entry names in `dependencies` is planned",
    )

    # Assert
    assert [sentence for sentence in sentences if sentence not in prose] == []


def test_should_place_the_review_section_after_the_lab_work_section_when_the_skill_is_read():
    # Arrange
    skill = REVIEW_LEAD_SKILL.read_text(encoding="utf-8")

    # Act
    places = [skill.index(BEFORE), skill.index(SECTION), skill.index(AFTER)]

    # Assert
    assert places == sorted(places)
