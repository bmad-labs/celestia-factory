"""Story 5.4: the Review Lead answers a questioned finding in its own thread (FR-10, AD-21).

`epics.md:1548-1549` and the Story's spec put the answer in the Review Lead skill: the thread reply with
the verdict file's `comment_id`, one point per comment, whether the finding stands and its citation, and
the rule that a posted verdict never changes.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

REVIEW_LEAD_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-review-lead" / "SKILL.md"
SECTION = "## Answer in the thread"
VERDICT = "## Post the verdict"
HELP = "## Ask for help"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "Answer in the same thread",
        "The Agent that owns the PR or the Delivery Manager may question a finding",
        "`request_id` `review-lead:comment:<pr>:<comment_id>:<exchange>`",
        "`target` `pr`",
        "`number` `<pr>`",
        "`in_reply_to` the finding's `comment_id` from the verdict file",
        "each answer has its own `request_id`",
        "a second answer in the same thread never replays the first",
        "One point per comment",
        "say whether the finding stands",
        "Quote its `cites`",
        "A verdict you posted never changes",
        "Settle a finding you withdraw, with the reason",
        "the Delivery Manager sends what stands",
        "Never open a new PR comment where a thread exists",
    ],
)
def test_should_name_the_clause_when_the_review_lead_reads_the_thread_section(wording):
    # Arrange
    prose = _prose(section(SECTION, REVIEW_LEAD_SKILL))

    # Act
    missing = wording not in prose

    # Assert
    assert missing is False


def test_should_place_the_thread_section_after_the_verdict_and_before_the_help_sections():
    # Arrange
    skill = REVIEW_LEAD_SKILL.read_text(encoding="utf-8")
    headings = [line for line in skill.splitlines() if line.startswith("## ")]

    # Act
    order = [headings.index(VERDICT), headings.index(SECTION), headings.index(HELP)]

    # Assert
    assert order == sorted(order)
