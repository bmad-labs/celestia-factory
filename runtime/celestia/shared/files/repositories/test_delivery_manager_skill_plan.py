"""Story 5.10: the DM merges a Plan PR that stays inside an approved work unit (FR-5, AD-16).

`epics.md:1665-1696` splits the two Plan PR paths: an in-Epic change merges on the Review Lead's verdict,
a new unit still takes the User's Decision Record, and a running Story's spec is Bronze until it is
parked. These tests read `skills/factory-delivery-manager/SKILL.md`.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

DM_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-delivery-manager" / "SKILL.md"
SECTION = "## Merge a Plan PR"
GOLD = "## Merge a Gold PR"
READINESS = "## Readiness drop"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "an approved work unit",
        "Decision Record is needed",
        "adds a work unit",
        "`celestia request`",
        "`action: merge`",
        "no `story_id`",
        "`factory/graded`",
        "`CF401`",
        "Bronze",
        "`to: parked`",
        "`CF304`",
        "`CF402`",
    ],
)
def test_should_name_the_plan_merge_step_when_the_dm_reads_the_section(wording):
    # Arrange
    plan = _prose(section(SECTION, DM_SKILL))

    # Act
    missing = wording not in plan

    # Assert
    assert missing is False


def test_should_place_the_plan_section_after_the_gold_merge_when_the_dm_reads_the_skill():
    # Arrange
    headings = [line for line in DM_SKILL.read_text(encoding="utf-8").splitlines() if line.startswith("## ")]

    # Act
    order = (headings.index(GOLD), headings.index(SECTION), headings.index(READINESS))

    # Assert
    assert order[0] < order[1] < order[2]


def test_should_park_the_named_story_when_a_plan_pr_answers_bronze():
    # Arrange
    plan = _prose(section(SECTION, DM_SKILL))

    # Act
    answer = "changes the spec of Story" in plan and "park" in plan

    # Assert
    assert answer is True


def test_should_send_the_po_back_to_the_question_when_a_plan_merge_names_a_moved_head():
    # Arrange
    plan = _prose(section(SECTION, DM_SKILL))
    expected = [
        "Read the PR's current head with `gh pr view <n> --json headRefOid`",
        "the PR's current head `sha`",
        "`CF101`: the `sha` you sent is not the PR's current head, because a commit moved it.",
        "`CF401`: the PR is at the head you named and no record covers that `pr`, `sha` and `work_unit`",
        "`CF402`: `staging` moved past the branch point. The PO rebases and asks again at the new head.",
    ]

    # Act
    missing = [phrase for phrase in expected if phrase not in plan]
    blames_cf402 = "or the head moved" in plan

    # Assert
    assert missing == []
    assert blames_cf402 is False
