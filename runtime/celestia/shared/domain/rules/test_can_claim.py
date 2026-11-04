from datetime import UTC, datetime

import pytest

from celestia.shared.domain.constants.timings import LAB_LOOP_CAP, LAB_REPLAN_CAP, PARKED_STORIES_PER_LAB
from celestia.shared.domain.entities.budget import Budget
from celestia.shared.domain.entities.meter import RateWindow
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.enums.budget_guard import BudgetGuard
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.rules.budget_guard import BUDGET_LIMIT, PAUSED, PLAN_LIMIT
from celestia.shared.domain.rules.can_claim import STORY_NOT_READY, UNKNOWN_STORY, can_claim

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
RESET = datetime(2026, 11, 2, 14, 0, tzinfo=UTC)
APPROVED = "0199a6f0-0310-7000-8000-000000000310"
UNIT = "epic-4"
LAB = "lab-1"


def _story(story_id="4-2", *, unit=UNIT, depends_on=(), touches=("src/story/**",), status="ready-for-dev"):
    return Story(
        id=story_id,
        unit=unit,
        title="Claim the next ready Story",
        kind="feature",
        depends_on=tuple(depends_on),
        touches=tuple(touches),
        blueprint_refs=(),
        order=1,
        spec_file=None,
        status=status,
    )


def _unit(*, approved_by=APPROVED):
    return WorkUnit(
        id=UNIT,
        flow="project",
        path=".ai-aftifacts/planning-artifacts/epics.md",
        reason="Several Stories share one design.",
        approved_by=approved_by,
    )


def _budget(spent_usd=0.0, five_pct=None):
    return Budget(
        day="2026-11-02",
        budget_usd=100.0,
        spent_usd=spent_usd,
        by_role={},
        guard=BudgetGuard.NORMAL,
        updated_at=NOW,
        five_hour=RateWindow(five_pct, RESET) if five_pct is not None else None,
    )


def _claim(**changes):
    arguments = {
        "story": _story(),
        "unit": _unit(),
        "stories": (_story("4-1", depends_on=(), status="done"), _story(), _story("4-3"), _story("4-4")),
        "runs": (),
        "budget": lambda: _budget(),
        "paused": lambda: False,
        "lab_id": LAB,
    }
    arguments.update(changes)
    return can_claim(**arguments)


def test_should_allow_the_claim_when_every_check_passes():
    # Arrange
    target = _claim

    # Act
    refusal = target()

    # Assert
    assert refusal is None


def test_should_refuse_cf411_when_the_plan_does_not_list_the_story():
    # Arrange
    plan = (_story("4-1", status="done"),)

    # Act
    refusal = _claim(stories=plan)

    # Assert
    assert refusal.code == UNKNOWN_STORY


def test_should_refuse_cf413_naming_approved_by_when_the_unit_has_none():
    # Arrange
    target = _claim

    # Act
    refusal = target(unit=_unit(approved_by=None))

    # Assert
    assert (refusal.code, "approved_by" in refusal.detail) == (STORY_NOT_READY, True)


def test_should_refuse_cf413_naming_the_dependency_when_it_is_not_done():
    # Arrange
    plan = (_story("4-1", depends_on=(), status="in-review"), _story(depends_on=("4-1",)))

    # Act
    refusal = _claim(stories=plan, story=_story(depends_on=("4-1",)))

    # Assert
    assert (refusal.code, "4-1" in refusal.detail) == (STORY_NOT_READY, True)


def test_should_refuse_cf413_naming_the_story_when_a_running_one_has_overlapping_touches():
    # Arrange
    plan = (_story("4-1", status="done"), _story(), _story("4-3", touches=("src/**",)))
    runs = (Run("4-3", RunState.BUILDING, "lab-2"),)

    # Act
    refusal = _claim(stories=plan, runs=runs)

    # Assert
    assert (refusal.code, "4-3" in refusal.detail) == (STORY_NOT_READY, True)


def test_should_refuse_cf413_when_a_running_story_the_plan_does_not_hold_may_touch_it():
    # Arrange
    plan = (_story("4-1", status="done"), _story())
    runs = (Run("9-9", RunState.BUILDING, "lab-2"),)

    # Act
    refusal = _claim(stories=plan, runs=runs)

    # Assert
    assert (refusal.code, "9-9" in refusal.detail) == (STORY_NOT_READY, True)


def test_should_allow_the_claim_when_the_overlapping_story_is_parked():
    # Arrange
    plan = (_story("4-1", status="done"), _story(), _story("4-3", touches=("src/**",)))
    runs = (Run("4-3", RunState.PARKED, "lab-2"),)

    # Act
    refusal = _claim(stories=plan, runs=runs)

    # Assert
    assert refusal is None


def test_should_refuse_cf413_naming_the_lab_when_another_one_holds_the_story():
    # Arrange
    target = _claim
    runs = (Run("4-2", RunState.PARKED, "lab-2"),)

    # Act
    refusal = target(runs=runs)

    # Assert
    assert (refusal.code, "lab-2" in refusal.detail) == (STORY_NOT_READY, True)


def test_should_allow_the_claim_when_the_same_lab_holds_the_parked_story():
    # Arrange
    target = _claim
    runs = (Run("4-2", RunState.PARKED, LAB),)

    # Act
    refusal = target(runs=runs)

    # Assert
    assert refusal is None


def _parked_stories(count, lab=LAB):
    return tuple(Run(f"4-{index + 3}", RunState.PARKED, lab) for index in range(count))


def test_should_refuse_cf413_naming_the_lab_the_count_and_the_resume_when_two_other_stories_are_parked():
    # Arrange
    target = _claim
    runs = _parked_stories(PARKED_STORIES_PER_LAB)

    # Act
    refusal = target(runs=runs)

    # Assert
    assert refusal.code == STORY_NOT_READY
    assert LAB in refusal.detail
    assert str(PARKED_STORIES_PER_LAB) in refusal.detail
    assert "resume" in refusal.detail


def test_should_allow_the_claim_when_one_other_story_is_parked():
    # Arrange
    target = _claim
    runs = _parked_stories(PARKED_STORIES_PER_LAB - 1)

    # Act
    refusal = target(runs=runs)

    # Assert
    assert refusal is None


def test_should_allow_the_resume_when_the_parked_stories_include_the_claimed_story():
    # Arrange
    target = _claim
    runs = (*_parked_stories(PARKED_STORIES_PER_LAB - 1), Run("4-2", RunState.PARKED, LAB))

    # Act
    refusal = target(runs=runs)

    # Assert
    assert refusal is None


def test_should_count_no_parked_story_of_another_lab_when_two_are_parked_there():
    # Arrange
    target = _claim
    runs = _parked_stories(PARKED_STORIES_PER_LAB, lab="lab-2")

    # Act
    refusal = target(runs=runs)

    # Assert
    assert refusal is None


def test_should_count_no_parked_story_the_plan_dropped_when_two_are_parked_there():
    # Arrange
    target = _claim
    runs = (Run("9-0", RunState.PARKED, LAB), Run("9-1", RunState.PARKED, LAB))

    # Act
    refusal = target(runs=runs)

    # Assert
    assert refusal is None


def test_should_count_only_the_plan_held_parked_story_when_one_was_dropped():
    # Arrange
    target = _claim
    runs = (*_parked_stories(PARKED_STORIES_PER_LAB - 1), Run("9-0", RunState.PARKED, LAB))

    # Act
    refusal = target(runs=runs)

    # Assert
    assert refusal is None


def test_should_refuse_cf413_before_cf410_when_the_lab_is_at_the_parked_cap_and_paused():
    # Arrange
    target = _claim
    runs = _parked_stories(PARKED_STORIES_PER_LAB)

    # Act
    refusal = target(runs=runs, paused=lambda: True)

    # Assert
    assert refusal.code == STORY_NOT_READY


@pytest.mark.parametrize(
    ("state", "lab_loop"),
    [
        (RunState.BUILDING, LAB_LOOP_CAP),
        (RunState.VALIDATING, LAB_LOOP_CAP),
    ],
)
def test_should_allow_the_claim_when_the_story_spent_three_lab_loops(state, lab_loop):
    # Arrange
    target = _claim
    runs = (Run("4-2", state, LAB, lab_loop=lab_loop),)

    # Act
    refusal = target(runs=runs)

    # Assert
    assert refusal is None


@pytest.mark.parametrize("state", [RunState.BUILDING, RunState.VALIDATING])
def test_should_refuse_cf413_naming_the_loops_and_the_rescue_when_the_cap_is_spent(state):
    # Arrange
    target = _claim
    runs = (Run("4-2", state, LAB, lab_loop=LAB_LOOP_CAP + LAB_REPLAN_CAP),)

    # Act
    refusal = target(runs=runs)

    # Assert
    assert refusal.code == STORY_NOT_READY
    assert f"has spent {LAB_LOOP_CAP + LAB_REPLAN_CAP} Lab loops" in refusal.detail
    assert "rescue" in refusal.detail


def test_should_allow_the_claim_when_a_parked_story_holds_four_lab_loops():
    # Arrange
    target = _claim
    runs = (Run("4-2", RunState.PARKED, LAB, lab_loop=LAB_LOOP_CAP + LAB_REPLAN_CAP),)

    # Act
    refusal = target(runs=runs)

    # Assert
    assert refusal is None


def test_should_allow_the_claim_when_a_reviewing_story_holds_four_lab_loops():
    # Arrange
    target = _claim
    runs = (Run("4-2", RunState.REVIEWING, LAB, lab_loop=LAB_LOOP_CAP + LAB_REPLAN_CAP),)

    # Act
    refusal = target(runs=runs)

    # Assert
    assert refusal is None


@pytest.mark.parametrize(
    ("changes", "code"),
    [
        ({"paused": lambda: True}, PAUSED),
        ({"budget": lambda: _budget(spent_usd=90.0)}, BUDGET_LIMIT),
        ({"budget": lambda: _budget(five_pct=90.0)}, PLAN_LIMIT),
        ({"paused": lambda: True, "budget": lambda: _budget(spent_usd=100.0)}, PAUSED),
    ],
)
def test_should_name_the_guard_when_the_factory_is_paused_or_a_limit_is_at_90_percent(changes, code):
    # Arrange
    target = _claim

    # Act
    refusal = target(**changes)

    # Assert
    assert (refusal.code, refusal.detail) == (code, None)


def test_should_name_the_readiness_check_before_the_guards_when_both_would_refuse():
    # Arrange
    target = _claim

    # Act
    refusal = target(unit=_unit(approved_by=None), paused=lambda: True)

    # Assert
    assert refusal.code == STORY_NOT_READY


def test_should_skip_the_guards_when_no_meter_pass_has_written_a_budget():
    # Arrange
    target = _claim

    # Act
    refusal = target(budget=lambda: None)

    # Assert
    assert refusal is None


def test_should_refuse_a_paused_factory_when_no_meter_pass_has_written_a_budget():
    # Arrange
    target = _claim

    # Act
    refusal = target(budget=lambda: None, paused=lambda: True)

    # Assert
    assert refusal.code == PAUSED
