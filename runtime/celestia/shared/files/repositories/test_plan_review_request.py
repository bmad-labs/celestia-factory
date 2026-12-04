"""Story 9.5: an in-Epic Plan PR is reviewed because one Agent asks for the verdict.

`epics.md:2346-2348` puts the review request in the PO and Delivery Manager skills, and the answer in the
Review Lead's own skill. The text is the deliverable, so these tests read the three Role skills.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

SKILLS = Path(__file__).resolve().parents[5] / "skills"


def _prose(heading: str, skill: str) -> str:
    """One section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(section(heading, SKILLS / skill / "SKILL.md").split())


@pytest.mark.parametrize(
    "wording",
    [
        "Ask the Review Lead to review that head",
        "`verdict` inbox item",
        "never recheck on a timer",
    ],
)
def test_should_ask_the_review_lead_for_an_in_epic_plan_pr_when_the_po_reads_the_fix_section(wording):
    # Arrange
    fix = _prose("### Fix Stories first", "factory-po")

    # Act
    missing = wording not in fix

    # Assert
    assert missing is False


@pytest.mark.parametrize(
    "wording",
    [
        "Ask the Review Lead to review the head",
        "on its `approve` verdict",
        "never recheck on a timer",
    ],
)
def test_should_request_the_merge_on_the_verdict_when_the_dm_reads_the_plan_section(wording):
    # Arrange
    plan = _prose("## Merge a Plan PR", "factory-delivery-manager")

    # Act
    missing = wording not in plan

    # Assert
    assert missing is False


@pytest.mark.parametrize(
    "wording",
    [
        "asks you to review a Plan PR",
        "`celestia review verdict`",
        "no `story_id`",
        "never poll or recheck on a timer",
    ],
)
def test_should_answer_a_plan_review_request_with_one_verdict_when_the_review_lead_reads_the_review_section(
    wording,
):
    # Arrange
    review = _prose("## Review a Story PR", "factory-review-lead")

    # Act
    missing = wording not in review

    # Assert
    assert missing is False
