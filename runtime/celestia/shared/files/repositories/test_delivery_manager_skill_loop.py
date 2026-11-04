"""Story 4.8: the Delivery Manager loops a failed Story, replans once, then rescues.

`epics.md:1395-1402` and the spec's D1 put the model's four decisions in the DM skill: loop or replan, the
fix list, the rescue wording, and the intent-gap and deferred-work routes. The numbers it states must be
`LAB_LOOP_CAP` and `LAB_REPLAN_CAP`, so a constant drift fails this test.
"""

from pathlib import Path

import pytest

from celestia.shared.domain.constants.timings import LAB_LOOP_CAP, LAB_REPLAN_CAP
from celestia.shared.files.repositories.po_skill_section import section

DM_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-delivery-manager" / "SKILL.md"
SECTION = "## Loop a failed Story"
VALIDATE = "## Validate a Story"
HELP = "## Ask for help"


def _prose(loop: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(loop.split())


@pytest.mark.parametrize(
    "wording",
    [
        "`lab_loop`",
        "`celestia records tail --record run-state",
        "`celestia run set` `to: claimed`",
        "`--lab-id <lab_id>`",
        "replan once",
        "`CF413`",
        "`rescue` Escalation",
        "what was tried, the options and your recommendation",
        "Help Request",
        "`celestia help-request move-up`",
        "`moved-up`",
        "`higher`",
        "PO Agent",
        "Architect Agent",
        "`celestia diary add`",
        "names the item and why it waits",
        "App Validator",
        "never skips a review step",
    ],
)
def test_should_name_the_loop_step_when_the_dm_reads_the_loop_section(wording):
    # Arrange
    loop = _prose(section(SECTION, DM_SKILL))

    # Act
    missing = wording not in loop

    # Assert
    assert missing is False


@pytest.mark.parametrize(
    "wording",
    [
        "`celestia handover write`",
        "`--scope story`",
        "what failed and what to change",
        "reads the note at boot",
    ],
)
def test_should_write_the_fix_list_where_the_next_dev_session_reads_it(wording):
    # Arrange
    loop = _prose(section(SECTION, DM_SKILL))

    # Act
    missing = wording not in loop

    # Assert
    assert missing is False


def test_should_name_the_deferred_item_and_why_it_waits_when_the_dm_drops_it():
    # Arrange
    loop = _prose(section(SECTION, DM_SKILL))

    # Act
    answer = "names the item and why it waits" in loop

    # Assert
    assert answer is True


def test_should_point_the_help_section_at_the_loop_rule_when_a_build_fails():
    # Arrange
    help_section = _prose(section(HELP, DM_SKILL))
    stale = ["build ends `blocked`", "3 tries failed"]

    # Act
    answer = ("`## Loop a failed Story`" in help_section, [wording in help_section for wording in stale])

    # Assert
    assert answer == (True, [False, False])


def test_should_state_the_loop_replan_and_rescue_counts_when_the_dm_reads_the_section():
    # Arrange
    loop = _prose(section(SECTION, DM_SKILL))
    expected = [
        f"`lab_loop` under {LAB_LOOP_CAP}",
        f"`lab_loop` at {LAB_LOOP_CAP}",
        f"`lab_loop` at {LAB_LOOP_CAP + LAB_REPLAN_CAP}",
    ]

    # Act
    missing = [wording for wording in expected if wording not in loop]

    # Assert
    assert missing == []


def test_should_place_the_loop_section_after_the_validation_section():
    # Arrange
    headings = [line for line in DM_SKILL.read_text(encoding="utf-8").splitlines() if line.startswith("## ")]

    # Act
    order = (headings.index(SECTION), headings.index(VALIDATE))

    # Assert
    assert order == (order[1] + 1, order[1])


def test_should_point_a_blocked_result_at_the_loop_section_when_the_dm_reads_the_validation_section():
    # Arrange
    validation = _prose(section(VALIDATE, DM_SKILL))

    # Act
    answer = "`## Loop a failed Story`" in validation

    # Assert
    assert answer is True


def test_should_leave_the_cycle_cap_to_the_settle_section_when_a_claim_is_refused():
    # Arrange
    loop = _prose(section(SECTION, DM_SKILL))

    # Act
    answer = ("`review_cycle`" in loop, "`## Rescue a reviewed PR`" in loop)

    # Assert
    assert answer == (False, False)
