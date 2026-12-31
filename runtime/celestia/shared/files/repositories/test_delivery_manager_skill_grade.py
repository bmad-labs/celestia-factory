"""Story 5.6: the Delivery Manager grades a reviewed PR (FR-33, AD-16).

The spec puts one section between `## Settle review comments` and `## Rescue a reviewed PR`: the
precondition, the request's fields, the one record read, the three grade lines and the Bronze claim. The
request id's `<sha12>` must stay the use case's own short SHA, or the retried request would key another
record.
"""

from pathlib import Path

import pytest

from celestia.modules.delivery.usecases import execute_request_usecase
from celestia.shared.files.repositories.po_skill_section import section

DM_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-delivery-manager" / "SKILL.md"
SECTION = "## Grade the PR"
SETTLE = "## Settle review comments"
RESCUE = "## Rescue a reviewed PR"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "settled every finding",
        "`$CELESTIA_BLUEPRINT_DESIGN`",
        "ask the Operations Director with one `SendMessage` for the Blueprint review",
        "`celestia blueprint review`",
        "`blueprint-conflict`",
        "`celestia request`",
        "`action: grade`",
        "`delivery-manager:request:grade:<pr>:<sha12>`",
        "`celestia records tail --record grades --story-id <story_id> --n 1`",
        "`grade`",
        "`failed_checks`",
        "`risk_flags`",
        "`gold`",
        "`silver`",
        "`bronze`",
        "the PR waits for the User",
        "`celestia handover write`",
        "`celestia run set` `to: claimed`",
        "`--lab-id <lab_id>`",
        "`--pr <pr>`",
        "one Review Cycle",
        "answers the stored `grade.pr`",
    ],
)
def test_should_name_the_grade_step_when_the_dm_reads_the_grade_section(wording):
    # Arrange
    grade = _prose(section(SECTION, DM_SKILL))

    # Act
    missing = wording not in grade

    # Assert
    assert missing is False


def test_should_place_the_grade_section_between_settle_and_rescue_when_the_dm_reads_the_skill():
    # Arrange
    headings = [line for line in DM_SKILL.read_text(encoding="utf-8").splitlines() if line.startswith("## ")]

    # Act
    order = (headings.index(SETTLE), headings.index(SECTION), headings.index(RESCUE))

    # Assert
    assert order[0] < order[1] < order[2]


def test_should_point_the_approve_bullet_at_the_grade_section_when_the_dm_approves():
    # Arrange
    settle = _prose(section(SETTLE, DM_SKILL))

    # Act
    answer = "`## Grade the PR`" in settle

    # Assert
    assert answer is True


def test_should_keep_the_request_id_sha_at_the_use_cases_short_length_when_the_dm_asks():
    # Arrange
    grade = _prose(section(SECTION, DM_SKILL))
    sha = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"

    # Act
    expected = f"delivery-manager:request:grade:51:{sha[: execute_request_usecase.GRADE_SHORT_SHA]}"

    # Assert
    assert execute_request_usecase.GRADE_SHORT_SHA == 12
    assert expected == f"delivery-manager:request:grade:51:{sha[:12]}"
    assert "`delivery-manager:request:grade:<pr>:<sha12>`" in grade


def test_should_keep_the_silver_and_gold_sentences_when_the_dm_reads_the_grade_section():
    # Arrange
    grade = _prose(section(SECTION, DM_SKILL))
    expected = [
        "one `silver-review` Escalation as one comment on the PR",
        "names every `risk_flags` entry with its path and its code",
        "shows the last grade as a label on the PR: `gold`, `silver` or `bronze`",
        "No fix list and no reply.",
        "`silver-review` Escalation",
        "`## Wait for the User's review`",
    ]

    # Act
    missing = [wording for wording in expected if wording not in grade]

    # Assert
    assert missing == []


def test_should_not_claim_cf302_when_the_dm_grades_the_same_sha_again():
    # Arrange
    grade = _prose(section(SECTION, DM_SKILL))

    # Act
    stale = "CF302" in grade

    # Assert
    assert stale is False
    assert "answers the stored `grade.pr`" in grade


@pytest.mark.parametrize(
    "wording",
    [
        "`celestia records tail --record health --n 1`",
        "`blueprint:drift` problem names this Story, do not grade it yet",
        "`stale-blueprint`",
        "Send the PO one `SendMessage` to check the Story",
        "With `stale-blueprint`, ask the PO to check the Story first",
        "The grade at one SHA never changes",
        "the Dev Agent merges `origin/staging` into the Story branch and pushes",
    ],
)
def test_should_have_the_po_check_the_story_first_when_its_blueprint_moved(wording):
    # Arrange
    grade = _prose(section(SECTION, DM_SKILL))

    # Act
    stated = wording in grade

    # Assert
    assert stated
