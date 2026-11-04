"""Story 4.9: the Delivery Manager parks a waiting Story and pulls the next one.

`epics.md:1404-1422` and the spec's D1 put the model's five decisions in the DM skill: when to park, the
`--reason`, the next claim, the cap and the resume. The count it states must be
`PARKED_STORIES_PER_LAB`, so a constant drift fails this test.
"""

from pathlib import Path

import pytest

from celestia.shared.domain.constants.timings import PARKED_STORIES_PER_LAB
from celestia.shared.files.repositories.po_skill_section import section

DM_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-delivery-manager" / "SKILL.md"
SECTION = "## Park a waiting Story"
LOOP = "## Loop a failed Story"
HELP = "## Ask for help"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "`claimed`, `building`, `validating` or `reviewing`",
        "`to: parked`",
        "`--reason`",
        "Escalation",
        "`story-end`",
        "`parked: true`",
        "stays under the Lab",
        "next ready Story in the global order",
        "`CF413`",
        "same `--lab-id`",
        "spends no Lab loop",
        "spec path",
        "`CF405`",
        "Never destroy the Lab",
    ],
)
def test_should_name_the_park_step_when_the_dm_reads_the_park_section(wording):
    # Arrange
    park = _prose(section(SECTION, DM_SKILL))

    # Act
    missing = wording not in park

    # Assert
    assert missing is False


def test_should_state_the_cap_and_the_resume_when_the_dm_reads_the_park_section():
    # Arrange
    park = _prose(section(SECTION, DM_SKILL))
    expected = [
        f"{PARKED_STORIES_PER_LAB} parked Stories",
        f"At {PARKED_STORIES_PER_LAB}, the next claim answers `CF413`",
        "names the Lab, the count and the resume",
    ]

    # Act
    missing = [wording for wording in expected if wording not in park]

    # Assert
    assert missing == []


def test_should_place_the_park_section_after_the_loop_section():
    # Arrange
    headings = [line for line in DM_SKILL.read_text(encoding="utf-8").splitlines() if line.startswith("## ")]

    # Act
    order = (headings.index(SECTION), headings.index(LOOP), headings.index(HELP))

    # Assert
    assert order == (order[1] + 1, order[1], order[1] + 2)
