"""Story 7.5: the Operations Director interviews Agents in the `interviews` Channel (FR-24).

`epics.md:1882-1897` puts the question, the answer and the report summary in the OD skill. The text is
the deliverable, so the tests read it.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

OD_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-operations-director" / "SKILL.md"
INTERVIEWS = "## Interviews"
DAILY = "## Daily review"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "celestia channel post",
        "--channel interviews",
        "--to '[\"lab-1-dev\"]'",
        "--topic interview",
        "one short question per post",
        "Every question names what it is about",
        "Ask an idle Agent",
        "`celestia records tail --record channel --channel interviews --n 50`",
        "`reply_to`",
        "Once a question has a reply",
        "`celestia channel add-member`",
        "Never write holdout text",
    ],
)
def test_should_name_the_interview_command_and_the_report_summary_when_the_od_reads_the_section(wording):
    # Arrange
    interviews = _prose(section(INTERVIEWS, OD_SKILL))

    # Act
    missing = wording not in interviews

    # Assert
    assert missing is False


@pytest.mark.parametrize(
    "wording",
    [
        "A reply is one `channel.message` addressed to you whose `reply_to` names your question",
        "put a short summary of the questions and the answers in the next daily report",
    ],
)
def test_should_keep_the_questions_and_the_answers_in_the_channel_when_the_od_reads_the_section(wording):
    # Arrange
    interviews = _prose(section(INTERVIEWS, OD_SKILL))

    # Act
    covered = wording in interviews

    # Assert
    assert covered is True


def test_should_name_the_interview_summary_as_a_report_part_when_the_od_reads_the_daily_section():
    # Arrange
    daily = _prose(section(DAILY, OD_SKILL))

    # Act
    covered = "the interview questions you asked and the answers you read" in daily

    # Assert
    assert covered is True
