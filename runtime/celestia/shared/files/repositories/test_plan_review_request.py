"""Story 9.5: an in-Epic Plan PR is reviewed because one Agent asks for the verdict.

`epics.md:2346-2348` puts the review request in the PO and Delivery Manager skills, and the answer in the
Review Lead's own skill. The PO asks with a `message` or `help` item, the Review Lead answers the asker,
and the verdict still goes to the Delivery Manager. The text is the deliverable, so these tests read the
three Role skills.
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
        "one `SendMessage` to its display name",
        "it answers you",
        "`celestia help-request open` from you starts at the Delivery Manager",
        "`verdict` item still goes to the Delivery Manager",
        "Never recheck on a timer",
    ],
)
def test_should_ask_the_review_lead_with_an_item_when_the_po_reads_the_plan_section(wording):
    # Arrange
    plan = _prose("### The Plan PR", "factory-po")

    # Act
    missing = wording not in plan

    # Assert
    assert missing is False


def test_should_address_the_review_request_to_the_review_lead_not_the_delivery_manager():
    # Arrange
    plan = _prose("### The Plan PR", "factory-po")

    # Act
    addressed = "`SendMessage` to its display name" in plan
    warns = "`celestia help-request open` from you starts at the Delivery Manager" in plan

    # Assert
    assert (addressed, warns) == (True, True)


def test_should_not_readmit_the_help_request_leg_when_the_po_reads_the_plan_section():
    # Arrange
    plan = _prose("### The Plan PR", "factory-po")

    # Act
    exact = "Ask the Review Lead to review that head with one `SendMessage` to its display name" in plan
    refused = "or with `celestia help-request open`" in plan
    only_warning = plan.count("`celestia help-request open`") == 1

    # Assert
    assert (exact, refused, only_warning) == (True, False, True)


def test_should_not_readmit_the_help_request_leg_when_the_po_reads_the_fix_section():
    # Arrange
    fix = _prose("### Fix Stories first", "factory-po")

    # Act
    exact = "Ask the Review Lead for that review with one `SendMessage` to its display name" in fix
    refused = "or with `celestia help-request open`" in fix
    only_warning = fix.count("`celestia help-request open`") == 1

    # Assert
    assert (exact, refused, only_warning) == (True, False, True)


@pytest.mark.parametrize(
    "wording",
    [
        "Ask the Review Lead for that review",
        "one `SendMessage` to its display name",
        "the Review Lead answers you",
        "`celestia help-request open` from you starts at the Delivery Manager",
        "`verdict` item still goes to the Delivery Manager",
        "never recheck on a timer",
    ],
)
def test_should_ask_the_review_lead_with_an_item_when_the_po_reads_the_fix_section(wording):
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
        "answer that asker",
        "`celestia help-request reply` when its item is a help request",
        "otherwise one `SendMessage`",
        "`celestia review verdict`",
        "no `story_id`",
        "verdict item goes to the Delivery Manager",
        "Never poll or recheck on a timer",
    ],
)
def test_should_answer_the_asker_and_keep_the_verdict_for_the_dm_when_the_review_lead_reads_the_review_section(
    wording,
):
    # Arrange
    review = _prose("## Review a Story PR", "factory-review-lead")

    # Act
    missing = wording not in review

    # Assert
    assert missing is False
