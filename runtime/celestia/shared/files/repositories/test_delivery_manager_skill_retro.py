"""Story 6.3: the Delivery Manager runs the retrospective and opens the Retro PR (FR-31, AD-23).

`epics.md` Story 6.3 and the spec put one section between `## Merge a Plan PR` and `## Readiness drop`:
the notice that starts the run, the `-H` target, the previous document, the three outputs, the merge on the
Review Lead's verdict, and the re-run a conflict asks for.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

DM_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-delivery-manager" / "SKILL.md"
SECTION = "## Run the retrospective"
PLAN = "## Merge a Plan PR"
DROP = "## Readiness drop"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "last Story of a work unit is merged or parked",
        "`bmad-retrospective` headless",
        "`-H`",
        "the Epic number for a project unit, the spec folder path for a quick unit",
        '`bmad-retrospective -H "$CELESTIA_SPECS/<unit>"`',
        "`parked` item is a heads-up",
        "wait for the `merged` item for that unit",
        "the User decides the Story stays parked",
        "Phase 4's machine verdict is rejected when any story remained unfinished",
        "at least one of the two documents",
        "the item's `ref`",
        "`$CELESTIA_FILE_EPIC_RETRO`, with the Epic number for its first `*`",
        "`$CELESTIA_FILE_RETROSPECTIVE`",
        "`retro/<slug>`",
        "`$CELESTIA_SPECS/*/$CELESTIA_FILE_RETROSPECTIVE`",
        "`CF412`",
        "`action: merge`",
        "no `story_id`",
        "the Review Lead's `approve` verdict at the head SHA",
        "no Decision Record, no grade, no `approved_by` commit",
        "one at a time with Plan PRs",
    ],
)
def test_should_name_the_retro_run_when_the_dm_reads_the_section(wording):
    # Arrange
    prose = _prose(section(SECTION, DM_SKILL))

    # Act
    missing = wording not in prose

    # Assert
    assert missing is False


def test_should_send_a_conflict_back_to_a_rerun_when_the_dm_reads_the_section():
    # Arrange
    prose = _prose(section(SECTION, DM_SKILL))

    # Act
    reruns = all(
        phrase in prose
        for phrase in (
            "`CF402`",
            "Re-run `bmad-retrospective` on the new `staging`, open the PR again and ask at its new head",
            "Do not rebase the document and do not edit it by hand",
        )
    )

    # Assert
    assert reruns is True


def test_should_place_the_retro_section_between_the_plan_merge_and_readiness_when_the_skill_is_read():
    # Arrange
    skill = DM_SKILL.read_text(encoding="utf-8")

    # Act
    places = [skill.index(PLAN), skill.index(SECTION), skill.index(DROP)]

    # Assert
    assert places == sorted(places)
