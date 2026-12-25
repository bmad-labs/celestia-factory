"""Story 5.9: the PO puts a `kind: fix` Story at the front of the build order (FR-32).

`epics.md:1658-1659` makes the fix Story the PO's write, inside the plan the normal review path decides;
these tests read `skills/factory-po/SKILL.md`.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

PO_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-po" / "SKILL.md"
SECTION = "### Fix Stories first"
SETUP = "### Setup Stories first"
PLAN = "### The Plan PR"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "`celestia records tail --record readiness --n 1`",
        "`previous`",
        "`merge_pr`",
        "`failed_checks`",
        "`kind: fix`",
        "after the Stories it depends on",
        "naming that unit's Setup Stories",
        "`touches`",
        "`CF401`",
        "Review Lead's `approve` verdict",
        "adds a work unit",
        "`celestia records tail --record staging-holdouts --n 100`",
        "`fix_story_id`",
    ],
)
def test_should_name_the_fix_story_step_when_the_po_reads_the_section(wording):
    # Arrange
    fix = _prose(section(SECTION, PO_SKILL))

    # Act
    missing = wording not in fix

    # Assert
    assert missing is False


def test_should_put_the_fix_section_between_setup_and_the_plan_when_the_po_reads_the_skill():
    # Arrange
    headings = [line for line in PO_SKILL.read_text(encoding="utf-8").splitlines() if line.startswith("### ")]

    # Act
    order = (headings.index(SETUP), headings.index(SECTION), headings.index(PLAN))

    # Assert
    assert order == (order[0], order[0] + 1, order[0] + 2)


def test_should_name_one_fix_story_after_the_stories_it_depends_on_when_the_grade_drops():
    # Arrange
    fix = _prose(section(SECTION, PO_SKILL))

    # Act
    stated = "one Story with `kind: fix`" in fix and "the unit's other feature Stories" in fix

    # Assert
    assert stated is True
