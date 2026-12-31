"""Story 4.11: the Delivery Manager reads a health digest and answers it (FR-27).

`epics.md:1456-1457` and the spec's task for the skill put the model's answer in the DM skill: read the
digest by `ref`, fix what it can, ask the PO Agent for Stories, and open one Escalation only when it cannot.
The text is the deliverable, so the tests read it.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

DM_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-delivery-manager" / "SKILL.md"
SECTION = "## Health digest"
PARK = "## Park a waiting Story"
HELP = "## Ask for help"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "`celestia records tail --record health --n 1`",
        "`celestia records show` `--record health` `--id <ref>`",
        "`stuck-lab`",
        "`stale-claim`",
        "`staging-failing`",
        "`health-problem`",
        "`dependency-changed`",
        "`blocked-session`",
        "`hung-session`",
        "Fix it yourself",
        "Ask the PO Agent for Stories",
        "Open one Escalation",
    ],
)
def test_should_name_the_digest_and_its_three_answers_when_the_dm_reads_the_health_section(wording):
    # Arrange
    health = _prose(section(SECTION, DM_SKILL))

    # Act
    missing = wording not in health

    # Assert
    assert missing is False


@pytest.mark.parametrize(
    "wording",
    [
        "problem that the previous digest did not name",
        "A problem that persists stays in every digest and keeps its unacked item",
        "expect no new item on each digest",
        "do not open a second Escalation for the same problem",
        "an item acked while the problem still stands comes back as a new item",
        "Never reply to a runner doorbell",
    ],
)
def test_should_name_the_new_problem_only_rule_when_the_dm_reads_the_health_section(wording):
    # Arrange
    health = _prose(section(SECTION, DM_SKILL))

    # Act
    missing = wording not in health

    # Assert
    assert missing is False


def test_should_place_the_health_section_after_the_park_section():
    # Arrange
    headings = [line for line in DM_SKILL.read_text(encoding="utf-8").splitlines() if line.startswith("## ")]

    # Act
    park, health, help = headings.index(PARK), headings.index(SECTION), headings.index(HELP)

    # Assert
    assert (health, headings.index("## Research"), help) == (park + 1, park + 2, park + 3)
