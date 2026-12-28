"""Story 5.5: the Delivery Manager rescues a PR that spent its Review Cycles.

`epics.md:1561-1565` and the spec's D9 put the model's judgement in the DM skill: what was tried, where the
two Agents disagree, the options, the park and the resume. The number the text states must be
`REVIEW_CYCLE_CAP`, so a constant drift fails this test.
"""

from pathlib import Path

import pytest

from celestia.shared.domain.constants.timings import REVIEW_CYCLE_CAP
from celestia.shared.files.repositories.po_skill_section import section

DM_SKILL = Path(__file__).resolve().parents[5] / "skills" / "factory-delivery-manager" / "SKILL.md"
SECTION = "## Rescue a reviewed PR"
SETTLE = "## Settle review comments"
GRADE = "## Grade the PR"


def _prose(text: str) -> str:
    """The section on one line, so an assertion names a phrase wherever the text wraps."""
    return " ".join(text.split())


@pytest.mark.parametrize(
    "wording",
    [
        "`CF413`",
        "names `review_cycle`",
        "`celestia records tail --record run-state --story-id <story_id> --n 1`",
        "newest run record",
        "Handover Notes",
        "`verdict` item's `ref`",
        "finding that stands",
        "`celestia escalation open`",
        "a new `request_id`",
        "`escalation_kind` `rescue`",
        "the `question` you need answered",
        "the `story_id`",
        "and the `pr`",
        "`details` with the code quoted",
        "at least two options",
        "your recommendation",
        "This piece of work waits. Other work goes on.",
        "`default_safe: false`",
    ],
)
def test_should_say_what_the_rescue_escalation_carries_when_the_dm_reads_the_section(wording):
    # Arrange
    target = _prose(section(SECTION, DM_SKILL))

    # Act
    answer = wording in target

    # Assert
    assert answer is True


@pytest.mark.parametrize(
    "wording",
    [
        "`celestia run set`",
        "`to: parked`",
        "`--reason`",
        "names the Escalation",
        "`--pr <pr>`",
        "next ready Story",
        "waits until the User answers",
        "an `open` Escalation never lets the Story resume",
        "`celestia decision record`",
        "`to: claimed`",
        "`--lab-id`",
        "spends",
        "no Review Cycle",
        "holds no answered `rescue` Escalation",
        "A further send-back asks the User again",
        "Never raise the cap or reset the counter",
    ],
)
def test_should_park_resume_and_keep_the_counter_when_the_dm_reads_the_section(wording):
    # Arrange
    target = _prose(section(SECTION, DM_SKILL))

    # Act
    answer = wording in target

    # Assert
    assert answer is True


def test_should_state_the_cycle_cap_when_the_dm_reads_the_rescue_section():
    # Arrange
    target = _prose(section(SECTION, DM_SKILL))
    expected = [
        f"spent its {REVIEW_CYCLE_CAP} Review Cycles",
        "refuses the sixth claim",
    ]

    # Act
    missing = [wording for wording in expected if wording not in target]

    # Assert
    assert missing == []


def test_should_name_the_count_first_when_the_dm_reads_the_rescue_steps():
    # Arrange
    target = _prose(section(SECTION, DM_SKILL))
    opened = [
        target.index("Read the count"),
        target.index("Read what was tried"),
        target.index("Open one Escalation"),
        target.index("Park the Story"),
        target.index("Resume after the answer"),
    ]

    # Act
    ordered = opened == sorted(opened)

    # Assert
    assert ordered is True


def test_should_place_the_rescue_section_after_the_settle_section():
    # Arrange
    headings = [line for line in DM_SKILL.read_text(encoding="utf-8").splitlines() if line.startswith("## ")]

    # Act
    order = (headings.index(SETTLE), headings.index(GRADE), headings.index(SECTION))

    # Assert
    assert order[0] < order[1] < order[2]
