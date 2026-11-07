from datetime import UTC, datetime, timedelta

import pytest

from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.run_state import RunState
from celestia.shared.domain.rules.epic_restart import (
    EPIC_RESTART_ROLES,
    epic_handover_written,
    epic_restart_key,
    epic_restart_notice,
    handover_command,
    review_in_flight,
    unit_last_story,
    unit_still_running,
)
from celestia.shared.domain.rules.shutdown_notice import SAVE

NOW = datetime(2026, 11, 7, 9, 0, tzinfo=UTC)
LATER = NOW + timedelta(minutes=5)
EARLIER = NOW - timedelta(minutes=5)
AGENT = "delivery-manager"
UNIT = "epic-6"
WORK_UNIT = WorkUnit(
    id=UNIT,
    flow="project",
    path=".ai-aftifacts/planning-artifacts/epics.md",
    reason="Several Stories share one design.",
    approved_by="po:decision:plan",
)


def _story(story_id: str, unit: str = "epic-6") -> Story:
    return Story(
        id=story_id,
        unit=unit,
        title=f"Story {story_id}",
        kind="feature",
        depends_on=(),
        touches=(),
        blueprint_refs=(),
        order=1,
        spec_file=None,
    )


def _run(story_id: str, state: RunState) -> Run:
    return Run(story_id=story_id, state=state)


def _note(scope: str, now: datetime = NOW) -> Record:
    return Record.create(AGENT, "handover.written", f"{AGENT}:handover:{scope}", {"scope": scope}, now)


def test_should_name_the_two_shared_roles_when_the_epic_restart_roles_are_read():
    # Arrange
    expected = (Role.DELIVERY_MANAGER, Role.REVIEW_LEAD)

    # Act
    roles = EPIC_RESTART_ROLES

    # Assert
    assert roles == expected


def test_should_name_the_handover_before_the_save_when_the_restart_notice_is_written():
    # Arrange
    handover = "celestia handover write --scope epic --work-unit epic-6"

    # Act
    text = epic_restart_notice(UNIT)

    # Assert
    assert text.index(handover) < text.index(SAVE)


def test_should_name_the_handover_command_first_when_the_restart_notice_is_written():
    # Arrange
    command = "`celestia handover write --scope epic"

    # Act
    text = epic_restart_notice(UNIT)

    # Assert
    assert text.startswith(command)


@pytest.mark.parametrize("unit", ["epic-7", f"spec-{'a' * 20}"], ids=["epic", "quick"])
def test_should_keep_the_save_when_the_restart_notice_is_written(unit):
    # Arrange
    save = SAVE

    # Act
    text = epic_restart_notice(unit)

    # Assert
    assert (text.endswith(save), len(text) <= 200) == (True, True)


def test_should_print_the_request_id_flag_in_the_handover_command():
    # Arrange
    flag = "--request-id"

    # Act
    command = handover_command(UNIT)

    # Assert
    assert flag in command


@pytest.mark.parametrize("unit", ["epic-7", f"spec-{'a' * 20}"], ids=["epic", "quick"])
def test_should_end_with_the_save_sentence_when_the_restart_notice_is_written(unit):
    # Arrange
    save = "celestia final-save"

    # Act
    text = epic_restart_notice(unit)

    # Assert
    assert (text.endswith(SAVE), save in text) == (True, True)


def test_should_key_the_restart_on_the_unit_its_last_story_and_the_role_when_a_notice_is_written():
    # Arrange
    expected = f"runner:notice:epic-restart:{UNIT}:6-2:review-lead"

    # Act
    key = epic_restart_key(WORK_UNIT, "6-2", "review-lead")

    # Assert
    assert key == expected


def test_should_key_two_endings_of_one_unit_apart_when_the_unit_is_replanned():
    # Arrange
    first = epic_restart_key(WORK_UNIT, "6-2", "delivery-manager")

    # Act
    second = epic_restart_key(WORK_UNIT, "6-4", "delivery-manager")

    # Assert
    assert first != second


def test_should_answer_the_plans_last_story_when_the_unit_is_read():
    # Arrange
    stories = [_story("6-1"), _story("6-2"), _story("5-7", unit="epic-5")]

    # Act
    story_id = unit_last_story(UNIT, stories)

    # Assert
    assert story_id == "6-2"


def test_should_answer_no_story_when_the_plan_holds_none_of_the_unit():
    # Arrange
    stories = [_story("5-7", unit="epic-5")]

    # Act
    story_id = unit_last_story(UNIT, stories)

    # Assert
    assert story_id is None


@pytest.mark.parametrize(
    ("state", "answer"),
    [
        (RunState.CLAIMED, "6-2"),
        (RunState.BUILDING, "6-2"),
        (RunState.VALIDATING, "6-2"),
        (RunState.REVIEWING, "6-2"),
        (RunState.GRADING, "6-2"),
        (RunState.MERGING, "6-2"),
    ],
)
def test_should_answer_the_running_story_when_a_story_of_the_unit_still_builds(state, answer):
    # Arrange
    stories = [_story("6-1"), _story("6-2")]
    runs = [_run("6-1", RunState.MERGED), _run("6-2", state)]

    # Act
    running = unit_still_running(UNIT, stories, runs)

    # Assert
    assert running == answer


def test_should_answer_none_when_every_story_is_merged_or_parked():
    # Arrange
    stories = [_story("6-1"), _story("6-2")]
    runs = [_run("6-1", RunState.MERGED), _run("6-2", RunState.PARKED)]

    # Act
    running = unit_still_running(UNIT, stories, runs)

    # Assert
    assert running is None


def test_should_answer_the_story_when_a_story_of_the_unit_has_no_run_state():
    # Arrange
    stories = [_story("6-1"), _story("6-2")]
    runs = [_run("6-1", RunState.MERGED)]

    # Act
    running = unit_still_running(UNIT, stories, runs)

    # Assert
    assert running == "6-2"


def test_should_ignore_a_running_story_of_another_unit_when_the_unit_is_read():
    # Arrange
    stories = [_story("5-7", unit="epic-5"), _story("6-1")]
    runs = [_run("5-7", RunState.BUILDING), _run("6-1", RunState.MERGED)]

    # Act
    running = unit_still_running(UNIT, stories, runs)

    # Assert
    assert running is None


def test_should_answer_none_when_every_story_is_merged():
    # Arrange
    stories = [_story("6-1")]
    runs = [_run("6-1", RunState.MERGED)]

    # Act
    running = unit_still_running(UNIT, stories, runs)

    # Assert
    assert running is None


@pytest.mark.parametrize("state", [RunState.REVIEWING, RunState.VALIDATING])
def test_should_answer_the_story_when_the_review_lead_still_works_it(state):
    # Arrange
    runs = [_run("6-1", RunState.MERGED), _run("5-7", state)]

    # Act
    story_id = review_in_flight(runs)

    # Assert
    assert story_id == "5-7"


@pytest.mark.parametrize("state", [RunState.CLAIMED, RunState.BUILDING, RunState.GRADING, RunState.MERGED])
def test_should_answer_none_when_no_run_holds_the_review_lead(state):
    # Arrange
    runs = [_run("6-1", state)]

    # Act
    story_id = review_in_flight(runs)

    # Assert
    assert story_id is None


def test_should_answer_true_when_an_epic_note_follows_the_notice():
    # Arrange
    records = [_note("checkpoint", EARLIER), _note("epic", LATER)]

    # Act
    written = epic_handover_written(records, NOW)

    # Assert
    assert written is True


def test_should_answer_true_when_the_epic_note_lands_at_the_notice_second():
    # Arrange
    records = [_note("epic", NOW)]

    # Act
    written = epic_handover_written(records, NOW)

    # Assert
    assert written is True


def test_should_answer_false_when_the_only_epic_note_is_older_than_the_notice():
    # Arrange
    records = [_note("epic", EARLIER)]

    # Act
    written = epic_handover_written(records, NOW)

    # Assert
    assert written is False


def test_should_answer_false_when_the_note_is_a_story_or_checkpoint_scope():
    # Arrange
    records = [_note("story", LATER), _note("checkpoint", LATER)]

    # Act
    written = epic_handover_written(records, NOW)

    # Assert
    assert written is False


def test_should_answer_false_when_the_note_time_does_not_read():
    # Arrange
    broken = Record("id", "soon", AGENT, "handover.written", "k2", {"scope": "epic"})

    # Act
    written = epic_handover_written([broken], NOW)

    # Assert
    assert written is False
