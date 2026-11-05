"""Story 6.1: the Delivery Manager reports a finished work unit to the User (FR-13, SM-1, SM-9).

`epics.md:1695-1700` makes one plain issue the Agent act; these tests read the `## Release report`
section of `skills/factory-delivery-manager/SKILL.md`, which is the text the DM follows.
"""

from pathlib import Path

from celestia.shared.files.repositories.po_skill_section import section

DM_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-delivery-manager" / "SKILL.md"
RELEASE = "## Release report"
READINESS = "## Readiness drop"
PARK = "## Park a waiting Story"
SECTIONS = ("## What was built", "## How to try it on staging", "## What to check")
FORBIDS = "Never write a run state, a Lab name, a record id, a Story id in a record, or a `celestia` command"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


def test_should_place_the_release_section_between_readiness_and_park():
    # Arrange
    headings = [line for line in DM_SKILL.read_text(encoding="utf-8").splitlines() if line.startswith("## ")]

    # Act
    order = (headings.index(READINESS), headings.index(RELEASE), headings.index(PARK))

    # Assert
    assert order[0] < order[1] < order[2]


def test_should_ask_for_the_three_sections_when_the_dm_reads_the_release_section():
    # Arrange
    release = _prose(section(RELEASE, DM_SKILL))

    # Act
    missing = [heading for heading in SECTIONS if heading not in release]

    # Assert
    assert missing == []


def test_should_forbid_the_factory_detail_when_the_dm_writes_the_body():
    # Arrange
    release = _prose(section(RELEASE, DM_SKILL))

    # Act
    forbidden = FORBIDS in release

    # Assert
    assert forbidden is True


def test_should_call_the_report_planned_user_work_and_not_an_interruption():
    # Arrange
    release = _prose(section(RELEASE, DM_SKILL))

    # Act
    planned = "planned User work (SM-9)" in release and "not an interruption (SM-1)" in release

    # Assert
    assert planned is True


def test_should_say_the_report_is_never_an_escalation():
    # Arrange
    release = _prose(section(RELEASE, DM_SKILL))

    # Act
    never = "never an Escalation" in release

    # Assert
    assert never is True


def test_should_name_the_issue_call_when_the_dm_opens_the_report():
    # Arrange
    release = _prose(section(RELEASE, DM_SKILL))

    # Act
    named = (
        "`celestia issue open`" in release
        and '"labels": ["factory:release"]' in release
        and '"assign_user": true' in release
        and '"request_id": "delivery-manager:release:<unit>:<sha7>"' in release
    )

    # Assert
    assert named is True
