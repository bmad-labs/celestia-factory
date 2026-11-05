"""Story 5.10: the PO asks for the User's Decision Record only when the plan adds a work unit (FR-5).

`epics.md:1665-1696` makes an in-Epic Plan PR merge on the Review Lead's verdict, so the PO's approval
loop names the new-unit case alone. These tests read `skills/factory-po/SKILL.md`.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

PO_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-po" / "SKILL.md"
SECTION = "### The User's approval of the plan"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "a change inside a work unit the User already approved",
        "Review Lead's `approve` verdict",
        "this section does not apply",
        "a new unit or a first split",
        "`celestia decision record`",
        "`subject: split`",
        "`new-epic`",
        "`CF401`",
        "the message names the reason",
    ],
)
def test_should_name_the_two_approval_paths_when_the_po_reads_the_section(wording):
    # Arrange
    approval = _prose(section(SECTION, PO_SKILL))

    # Act
    missing = wording not in approval

    # Assert
    assert missing is False
