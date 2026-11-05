from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.rules.release_report import ready_units

EPIC = WorkUnit("epic-6", "project", ".ai-aftifacts/planning-artifacts/epics.md", "One Feature.")
OTHER = WorkUnit("epic-7", "project", ".ai-aftifacts/planning-artifacts/epics.md", "The next Feature.")


def _story(story_id: str, unit: str, order: int, status: str | None) -> Story:
    return Story(
        id=story_id,
        unit=unit,
        title=f"Story {story_id}",
        kind="feature",
        depends_on=(),
        touches=(),
        blueprint_refs=(),
        order=order,
        spec_file=None,
        status=status,
    )


def test_should_answer_the_unit_when_every_story_is_done():
    # Arrange
    stories = [_story("6-1", "epic-6", 1, "done"), _story("6-2", "epic-6", 2, "done")]

    # Act
    ready = ready_units([EPIC], stories)

    # Assert
    assert ready == [EPIC]


def test_should_answer_nothing_when_one_story_is_not_done():
    # Arrange
    stories = [_story("6-1", "epic-6", 1, "done"), _story("6-2", "epic-6", 2, "in-review")]

    # Act
    ready = ready_units([EPIC], stories)

    # Assert
    assert ready == []


def test_should_answer_nothing_when_a_story_has_no_status():
    # Arrange
    stories = [_story("6-1", "epic-6", 1, None)]

    # Act
    ready = ready_units([EPIC], stories)

    # Assert
    assert ready == []


def test_should_answer_nothing_when_the_unit_has_no_story():
    # Arrange
    stories = [_story("6-1", "epic-6", 1, "done")]

    # Act
    ready = ready_units([OTHER], stories)

    # Assert
    assert ready == []


def test_should_answer_the_units_in_plan_order_when_both_are_ready():
    # Arrange
    stories = [
        _story("7-1", "epic-7", 1, "done"),
        _story("6-1", "epic-6", 2, "done"),
    ]

    # Act
    ready = ready_units([EPIC, OTHER], stories)

    # Assert
    assert ready == [OTHER, EPIC]


def test_should_answer_only_the_finished_unit_when_the_other_waits():
    # Arrange
    stories = [
        _story("6-1", "epic-6", 1, "done"),
        _story("7-1", "epic-7", 2, "building"),
        _story("7-2", "epic-7", 3, "ready-for-dev"),
    ]

    # Act
    ready = ready_units([EPIC, OTHER], stories)

    # Assert
    assert ready == [EPIC]
