"""Story 7.3: the Operations Director writes the daily review report (FR-23).

`epics.md:1847-1855` puts the report's parts, the waste list and the no-notification rule in the OD skill.
The text is the deliverable, so the tests read it.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

OD_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-operations-director" / "SKILL.md"
DAILY = "## Daily review"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "names the shared PRs that are open and wait to merge",
        "send the PO one `SendMessage` for a Plan PR",
        "`cost.summary`",
        "cost per Role",
        "Help Requests",
        "Escalations",
        "Health digests",
        "guard alerts",
        "unplanned compactions",
        "Diaries",
        "Channels",
        "Retrospective",
        "`bmad-deep-recon`",
        "`celestia wiki write`",
        "reports/<date>.md",
        "SM-1",
        "SM-10",
        "SM-1, user interruptions",
        "SM-2, Blueprint accuracy",
        "SM-3, product quality",
        "SM-4, hands-off merges",
        "SM-5, first-pass approval",
        "SM-6, cost per merged PR",
        "SM-7, Proposal impact",
        "SM-8, holdout pass rate",
        "SM-9, planned User work",
        "SM-10, merges that keep Gold",
        "≤ 10 a week",
        "≥ 90 %",
        "≥ 80 %",
        "target",
        "What went well",
        "What went wrong",
        "Cost per merged PR",
        "by Role",
        "rounds",
        "Profile",
        "similar size and kind",
        "a model, effort or window that does not fit the work",
        "contexts that grow large before compaction",
        "the same documents read again and again",
        "review work done twice",
        "LLM turns a script could do",
        "long help-ladder chats",
        "idle sessions",
        "cold-wake cache cost",
        "`CF101`",
    ],
)
def test_should_name_every_daily_report_part_when_the_od_reads_the_daily_section(wording):
    # Arrange
    daily = _prose(section(DAILY, OD_SKILL))

    # Act
    missing = wording not in daily

    # Assert
    assert missing is False


@pytest.mark.parametrize(
    "wording",
    [
        "The report notifies nobody.",
        "The User is not notified",
        "Start no Escalation",
        "send no message for the report",
    ],
)
def test_should_forbid_notifying_the_user_when_the_od_reads_the_report_rule(wording):
    # Arrange
    daily = _prose(section(DAILY, OD_SKILL))

    # Act
    missing = wording not in daily

    # Assert
    assert missing is False


@pytest.mark.parametrize("place", ["`message`", "Escalation", "Channel post", "GitHub text"])
def test_should_name_every_place_the_report_must_not_write_when_the_od_reads_the_notify_rule(place):
    # Arrange
    daily = _prose(section(DAILY, OD_SKILL))
    rule = "The report writes no `message`, no Escalation, no Channel post and no GitHub text."

    # Act
    covered = (rule in daily, place in rule)

    # Assert
    assert covered == (True, True)
