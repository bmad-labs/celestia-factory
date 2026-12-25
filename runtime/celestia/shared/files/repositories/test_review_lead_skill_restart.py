"""Story 6.4: the Review Lead restarts after each Epic and hands over first (FR-35, AD-1).

`epics.md` Story 6.4 names the six points the Review Lead's Handover Note covers. The section sits
between `## Boot` and `## Holdout Scenarios`, and the note is written before the save.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

LEAD_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-review-lead" / "SKILL.md"
HANDOVER = "## Handover Note"
BOOT = "## Boot"
HOLDOUTS = "## Holdout Scenarios"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "heading",
    [
        "**PRs in review with their cycle counts**",
        "**Open threads and disagreements**",
        "**PRs waiting for the User's approval**",
        "**Findings that keep coming back**",
        "**Agreed readings of unclear Blueprint sections**",
        "**Risks**",
    ],
)
def test_should_name_every_handover_heading_when_the_review_lead_reads_the_note(heading):
    # Arrange
    prose = _prose(section(HANDOVER, LEAD_SKILL))

    # Act
    missing = heading not in prose

    # Assert
    assert missing is False


def test_should_name_the_handover_before_the_save_when_the_review_lead_reads_the_note():
    # Arrange
    prose = _prose(section(HANDOVER, LEAD_SKILL))
    order = "Write the note before your save"

    # Act
    ordered = order in prose and prose.index(order) < prose.index("`celestia final-save`")

    # Assert
    assert ordered is True


def test_should_name_the_unit_and_the_text_when_the_review_lead_reads_the_handover_command():
    # Arrange
    prose = _prose(section(HANDOVER, LEAD_SKILL))
    command = '`celestia handover write --scope epic --work-unit <unit> --request-id <your-id> --text "<your note>"`'

    # Act
    named = command in prose

    # Assert
    assert named is True


def test_should_say_the_new_session_starts_with_no_transcript_when_the_review_lead_reads_the_note():
    # Arrange
    prose = _prose(section(HANDOVER, LEAD_SKILL))

    # Act
    stated = "The new session starts with no transcript" in prose

    # Assert
    assert stated is True


def test_should_place_the_note_between_boot_and_the_holdouts_when_the_skill_is_read():
    # Arrange
    skill = LEAD_SKILL.read_text(encoding="utf-8")

    # Act
    places = [skill.index(BOOT), skill.index(HANDOVER), skill.index(HOLDOUTS)]

    # Assert
    assert places == sorted(places)
