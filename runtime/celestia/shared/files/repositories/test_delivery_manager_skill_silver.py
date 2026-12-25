"""Story 5.8: the Delivery Manager parks a Silver PR and follows the User's review (FR-33, FR-12).

The spec puts one section after `## Merge a graded PR`: the park, the `user-review` item, the Decision Record
with `subject: silver-pr`, the merge request, the claim that spends no Review Cycle, and the PR-level reply.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

DM_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-delivery-manager" / "SKILL.md"
SECTION = "## Wait for the User's review"
MERGE = "## Merge a graded PR"
RESCUE = "## Rescue a reviewed PR"
GRADE = "## Grade the PR"
PARK = "## Park a waiting Story"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "`user-review` inbox item",
        "`celestia run set` with `to: parked`",
        "`--pr <pr>`",
        "`celestia decision record`",
        "`silver-pr`",
        "the `pr`, the graded `sha`",
        "`where`",
        "`celestia request` with `action: merge`",
        "`## Merge a graded PR`",
        "`celestia handover write` `--scope story`",
        "`to: claimed`",
        "spends no Review Cycle",
        "`celestia comment`",
        "no `in_reply_to`",
        "`question: true`",
        "Ask nothing more yourself",
        "one `request_id` for the first exchange and a new one for each later exchange",
    ],
)
def test_should_name_the_wait_step_when_the_dm_reads_the_silver_section(wording):
    # Arrange
    wait = _prose(section(SECTION, DM_SKILL))

    # Act
    missing = wording not in wait

    # Assert
    assert missing is False


def test_should_read_the_users_words_in_text_when_a_user_review_item_arrives():
    # Arrange
    wait = _prose(section(SECTION, DM_SKILL))

    # Act
    reads_text = "Read the User's words in the item's `text`" in wait
    old_rule = "Read the review or the comment at the item's `ref`" in wait

    # Assert
    assert reads_text is True
    assert old_rule is False


def test_should_place_the_silver_section_after_the_gold_merge_when_the_dm_reads_the_skill():
    # Arrange
    headings = [line for line in DM_SKILL.read_text(encoding="utf-8").splitlines() if line.startswith("## ")]

    # Act
    order = (headings.index(MERGE), headings.index(SECTION), headings.index(RESCUE))

    # Assert
    assert order == (order[0], order[0] + 1, order[0] + 2)


def test_should_write_the_fix_list_and_the_claim_when_the_user_asks_for_changes():
    # Arrange
    wait = _prose(section(SECTION, DM_SKILL))

    # Act
    answer = "The User wants changes" in wait and "`celestia run set` `to: claimed`" in wait

    # Assert
    assert answer is True


def test_should_keep_the_silver_bullet_pointing_at_the_wait_section_when_the_dm_reads_the_grade():
    # Arrange
    grade = _prose(section(GRADE, DM_SKILL))

    # Act
    answer = "`## Wait for the User's review`" in grade and "one comment on the PR" in grade

    # Assert
    assert answer is True


def test_should_name_the_grading_state_in_the_park_list_when_the_dm_reads_the_park_section():
    # Arrange
    park = _prose(section(PARK, DM_SKILL))

    # Act
    answer = "`claimed`, `building`, `validating`, `reviewing` or `grading`" in park

    # Assert
    assert answer is True
