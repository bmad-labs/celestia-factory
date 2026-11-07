"""Story 6.4: the Delivery Manager restarts after each Epic and hands over first (FR-35, AD-1).

`epics.md` Story 6.4 names the six points the Handover Note covers and the duties after the restart. The
section sits between `## Boot` and `## Holdout Scenarios`, and the note is written before the save.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

DM_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-delivery-manager" / "SKILL.md"
HANDOVER = "## Handover Note"
BOOT = "## Boot"
HOLDOUTS = "## Holdout Scenarios"
LABS = "## Labs"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "heading",
    [
        "**Stories still in progress and their status**",
        "**Open Help Requests and Escalations**",
        "**Answers owed to or by the User**",
        "**Decisions with reasons**",
        "**Lessons and risks**",
        "**Where the next Epic starts in the Ticket Tree**",
    ],
)
def test_should_name_every_handover_heading_when_the_dm_reads_the_note(heading):
    # Arrange
    prose = _prose(section(HANDOVER, DM_SKILL))

    # Act
    missing = heading not in prose

    # Assert
    assert missing is False


def test_should_name_the_handover_before_the_save_when_the_dm_reads_the_note():
    # Arrange
    prose = _prose(section(HANDOVER, DM_SKILL))
    order = "Write the note before your save"

    # Act
    ordered = order in prose and prose.index(order) < prose.index("`celestia final-save`")

    # Assert
    assert ordered is True


def test_should_name_the_unit_and_the_text_when_the_dm_reads_the_handover_command():
    # Arrange
    prose = _prose(section(HANDOVER, DM_SKILL))
    command = '`celestia handover write --scope epic --work-unit <unit> --request-id <your-id> --text "<your note>"`'

    # Act
    named = command in prose

    # Assert
    assert named is True


def test_should_say_the_new_session_starts_with_no_transcript_when_the_dm_reads_the_note():
    # Arrange
    prose = _prose(section(HANDOVER, DM_SKILL))

    # Act
    stated = "The new session starts with no transcript" in prose

    # Assert
    assert stated is True


def test_should_name_the_labs_the_lab_wikis_and_the_wiki_proposal_when_the_dm_reads_the_restart_section():
    # Arrange
    prose = _prose(section(LABS, DM_SKILL))

    # Act
    duties = all(
        phrase in prose
        for phrase in (
            "Open the next unit's Labs with new names",
            "promote the lasting parts of your Handover Note to those Lab Wikis",
            "`celestia wiki propose`",
        )
    )

    # Assert
    assert duties is True


def test_should_place_the_note_between_boot_and_the_holdouts_when_the_skill_is_read():
    # Arrange
    skill = DM_SKILL.read_text(encoding="utf-8")

    # Act
    places = [skill.index(BOOT), skill.index(HANDOVER), skill.index(HOLDOUTS)]

    # Assert
    assert places == sorted(places)
