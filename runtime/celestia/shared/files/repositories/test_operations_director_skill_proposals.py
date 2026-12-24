"""Story 7.6: the Operations Director's Proposal rule (FR-25).

`epics.md:1899-1921` puts the Proposal in the OD skill: one small change, the evidence, the metric it
should move, the past cases, the cost when it is a cost Proposal, the Blueprint Change PR for a Blueprint
finding, and the rollback. The text is the deliverable, so the test reads it.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

OD_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-operations-director" / "SKILL.md"
PROPOSALS = "## Proposals"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "Keep one Proposal to one small change",
        "`proposal/<slug>` branch",
        "The PR base is `main`",
        "Open with a plain summary",
        "`## Evidence`",
        "at least one link or path",
        "`## Metric`",
        "raise, lower, keep",
        "`## Past cases`",
        "past finished Stories",
        "`## Cost`",
        "expected cost per finished Story",
        "must not expect a drop in SM-2, SM-3, SM-5 or SM-8",
        "Blueprint Change PR",
        "locked deploy applies the change (Story 1.17)",
        "next daily reports say whether the metric moved",
        "rollback Proposal",
    ],
)
def test_should_name_the_one_change_and_the_rollback_when_the_od_reads_the_proposals_section(wording):
    # Arrange
    proposals = _prose(section(PROPOSALS, OD_SKILL))

    # Act
    missing = wording not in proposals

    # Assert
    assert missing is False


@pytest.mark.parametrize(
    "wording",
    [
        "You never merge with `gh`",
        "`director_merges_proposals`",
        "label `Manual`",
        "Never write the same change in another file to get past the label",
        "Ask the Review Lead",
        '"action": "merge-proposal"',
        "`Blueprint Changed — <date>`",
        "Never open a second issue",
        "undo a change, open the revert",
        "last good one is back",
    ],
)
def test_should_name_the_merge_steps_when_the_od_reads_the_safe_change_section(wording):
    # Arrange
    steps = _prose(section("### Merge a safe change", OD_SKILL))

    # Act
    missing = wording not in steps

    # Assert
    assert missing is False
