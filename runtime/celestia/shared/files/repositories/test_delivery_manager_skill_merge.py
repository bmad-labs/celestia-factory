"""Story 5.7: the Delivery Manager merges a Gold PR and marks the board (FR-12, AD-16, D15).

The spec puts one section between `## Grade the PR` and `## Rescue a reviewed PR`: the request's fields,
the answer's one read, the four codes, the claim that spends no Review Cycle, and the board column. The
request id's `<sha12>` must stay the use case's own short SHA, or the retried request would key another
record.
"""

from pathlib import Path

import pytest

from celestia.modules.delivery.usecases import execute_request_usecase
from celestia.shared.files.repositories.po_skill_section import section

DM_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-delivery-manager" / "SKILL.md"
SECTION = "## Merge a graded PR"
GRADE = "## Grade the PR"
WAIT = "## Wait for the User's review"
RESCUE = "## Rescue a reviewed PR"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "`gold` or a `silver` grade that does not wait for the User",
        "`celestia request`",
        "`action: merge`",
        "`story_id`",
        "`pr`",
        "`sha`",
        "`delivery-manager:request:merge:<pr>:<sha12>`",
        "`factory/graded`",
        "`CF401`",
        "`CF402`",
        "`CF403`",
        "`CF404`",
        "spends no Review Cycle",
        "`celestia board status`",
        "`Merged`",
    ],
)
def test_should_name_the_merge_step_when_the_dm_reads_the_merge_section(wording):
    # Arrange
    merge = _prose(section(SECTION, DM_SKILL))

    # Act
    missing = wording not in merge

    # Assert
    assert missing is False


def test_should_place_the_merge_section_after_the_grade_when_the_dm_reads_the_skill():
    # Arrange
    headings = [line for line in DM_SKILL.read_text(encoding="utf-8").splitlines() if line.startswith("## ")]

    # Act
    order = (
        headings.index(GRADE),
        headings.index(SECTION),
        headings.index(WAIT),
        headings.index(RESCUE),
    )

    # Assert
    assert order == (order[0], order[0] + 1, order[0] + 2, order[0] + 3)


def test_should_point_the_gold_bullet_at_the_merge_section_when_the_dm_reads_the_grade():
    # Arrange
    grade = _prose(section(GRADE, DM_SKILL))

    # Act
    answer = "`## Merge a graded PR`" in grade

    # Assert
    assert answer is True


def test_should_keep_the_request_id_sha_at_the_use_cases_short_length_when_the_dm_merges():
    # Arrange
    merge = _prose(section(SECTION, DM_SKILL))
    sha = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"

    # Act
    expected = f"delivery-manager:request:merge:51:{sha[: execute_request_usecase.GRADE_SHORT_SHA]}"

    # Assert
    assert execute_request_usecase.GRADE_SHORT_SHA == 12
    assert expected == f"delivery-manager:request:merge:51:{sha[:12]}"
    assert "`delivery-manager:request:merge:<pr>:<sha12>`" in merge


def test_should_name_the_claim_and_the_board_answer_when_the_dm_reads_the_merge_section():
    # Arrange
    merge = _prose(section(SECTION, DM_SKILL))
    expected = [
        "Write in the Story's Handover Note that `staging` moved, then run `celestia run set` with `to: claimed`.",
        "The Dev Agent merges the commit of that claim into the Story branch.",
        "That claim spends no Review Cycle, and the new PR head needs a new grade.",
        "After the `merged` answer, set the board column: `celestia board status` with the column `Merged`",
    ]

    # Act
    missing = [wording for wording in expected if wording not in merge]

    # Assert
    assert missing == []
