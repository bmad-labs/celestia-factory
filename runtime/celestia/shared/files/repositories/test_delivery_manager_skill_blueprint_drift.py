"""Story 6.6: the Delivery Manager answers a Blueprint drift notice (AD-19).

The text is the deliverable: the notice names a `done` Story and a changed section, and the DM reads
that section and asks the PO for a re-check Story instead of fixing the Blueprint itself.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

DM_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-delivery-manager" / "SKILL.md"
SECTION = "## Blueprint drift"
REPORT = "## A problem the User filed"
PARK = "## Park a waiting Story"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "`done` Story",
        "changed Blueprint section",
        "`ref`",
        "Read the changed section",
        "`SendMessage`",
        "re-check Story",
        "Do not fix it yourself",
    ],
)
def test_should_tell_the_delivery_manager_what_a_drift_notice_means(wording):
    # Arrange
    drift = _prose(section(SECTION, DM_SKILL))

    # Act
    missing = wording not in drift

    # Assert
    assert missing is False


def test_should_place_the_drift_section_between_the_user_report_and_park():
    # Arrange
    headings = [line for line in DM_SKILL.read_text(encoding="utf-8").splitlines() if line.startswith("## ")]

    # Act
    order = (headings.index(REPORT), headings.index(SECTION), headings.index(PARK))

    # Assert
    assert order[0] < order[1] < order[2]
