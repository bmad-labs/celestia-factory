"""Story 5.9: the Delivery Manager relays the staging sweep and asks the PO for a fix Story (FR-32).

`epics.md:1651-1660` and AD-20's staging validation bullet make the relay and the fix Story Agent acts;
these tests read the two sections of `skills/factory-delivery-manager/SKILL.md`.
"""

from pathlib import Path

import pytest

from celestia.shared.files.repositories.po_skill_section import section

DM_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-delivery-manager" / "SKILL.md"
DROP = "## Readiness drop"
MERGE = "## Merge a graded PR"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "`notice` inbox item",
        "`celestia records show --record readiness --id <ref>`",
        "`previous`, `grade`",
        "`merge_pr`",
        "`failed_checks`",
        "`SendMessage`",
        "`kind: fix`",
        "at the front of its work unit, after the Setup Stories it depends on",
        "Do not ask the User",
        "do not open an Escalation",
        "`fix_story_id`",
    ],
)
def test_should_name_the_drop_step_when_the_dm_reads_the_readiness_section(wording):
    # Arrange
    drop = _prose(section(DROP, DM_SKILL))

    # Act
    missing = wording not in drop

    # Assert
    assert missing is False


def test_should_ask_the_po_without_asking_the_user_when_the_grade_drops():
    # Arrange
    drop = _prose(section(DROP, DM_SKILL))

    # Act
    asked = "Ask the PO Agent for a fix Story. Do not ask the User" in drop

    # Assert
    assert asked is True


def test_should_say_do_not_ask_the_user_exactly_once_when_the_grade_drops():
    # Arrange
    drop = _prose(section(DROP, DM_SKILL))

    # Act
    occurrences = drop.lower().count("ask the user")
    only_forbidden = occurrences == 1 and "Do not ask the User" in drop

    # Assert
    assert only_forbidden is True


def test_should_relay_the_staging_validation_when_a_story_merged():
    # Arrange
    merge = _prose(section(MERGE, DM_SKILL))

    # Act
    relay = (
        "ask an idle App Validator to validate `staging`" in merge
        and "send one `SendMessage` that names the SHA" in merge
        and "`target: staging`" in merge
        and "every Holdout Scenario" in merge
    )

    # Assert
    assert relay is True


def test_should_say_what_happens_when_no_validator_is_idle():
    # Arrange
    merge = _prose(section(MERGE, DM_SKILL))

    # Act
    stated = (
        "the next merge or loop asks again" not in merge
        and "settles without those results after 30 minutes" in merge
        and "the next merge asks again" in merge
    )

    # Assert
    assert stated is True


def test_should_place_the_readiness_section_after_the_merge_and_wait_sections():
    # Arrange
    headings = [line for line in DM_SKILL.read_text(encoding="utf-8").splitlines() if line.startswith("## ")]

    # Act
    order = (headings.index(MERGE), headings.index(DROP))

    # Assert
    assert order[0] < order[1]
