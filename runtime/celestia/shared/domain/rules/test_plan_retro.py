from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.rules.plan_retro import (
    previous_unit,
    retro_document,
    retro_file,
    retro_request_id,
    retro_target,
)
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT

EPIC_5 = WorkUnit(
    "epic-5",
    "project",
    ".ai-aftifacts/planning-artifacts/epics.md",
    "Several Stories share one design.",
)
QUICK = WorkUnit(
    "spec-reset",
    "quick",
    ".ai-aftifacts/specs/spec-reset/SPEC.md",
    "One small, self-contained requirement.",
)
EPIC_6 = WorkUnit(
    "epic-6",
    "project",
    ".ai-aftifacts/planning-artifacts/epics.md",
    "The next Epic needs its own plan.",
)
UNITS = [EPIC_5, QUICK, EPIC_6]


def test_should_target_the_epic_number_with_headless_when_the_unit_is_project():
    # Arrange
    unit = EPIC_6

    # Act
    target = retro_target(unit)

    # Assert
    assert target == "-H 6"


def test_should_target_the_spec_folder_with_headless_when_the_unit_is_quick():
    # Arrange
    unit = QUICK

    # Act
    target = retro_target(unit)

    # Assert
    assert target == "-H .ai-aftifacts/specs/spec-reset"


def test_should_name_the_previous_units_retro_document_when_the_plan_lists_one_before_it():
    # Arrange
    unit = EPIC_6

    # Act
    before = (previous_unit(unit, UNITS), retro_document(QUICK, DEFAULT_LAYOUT))

    # Assert
    assert before == (QUICK, ".ai-aftifacts/specs/spec-reset/RETROSPECTIVE.md")


def test_should_name_the_previous_projects_retro_pattern_when_the_unit_follows_an_epic():
    # Arrange
    unit = QUICK

    # Act
    before = (previous_unit(unit, UNITS), retro_document(EPIC_5, DEFAULT_LAYOUT))

    # Assert
    assert before == (
        EPIC_5,
        ".ai-aftifacts/implementation-artifacts/epic-5-retro-*.md",
    )


def test_should_answer_no_previous_document_when_the_unit_is_the_first():
    # Arrange
    unit = EPIC_5

    # Act
    found = previous_unit(unit, UNITS)

    # Assert
    assert found is None


def test_should_answer_no_previous_document_when_the_plan_does_not_hold_the_unit():
    # Arrange
    unit = WorkUnit("epic-9", "project", ".ai-aftifacts/planning-artifacts/epics.md", "An Epic.")

    # Act
    before = previous_unit(unit, UNITS)

    # Assert
    assert before is None


def test_should_key_the_item_by_the_unit_the_story_and_its_ending():
    # Arrange
    unit = EPIC_6

    # Act
    key = retro_request_id(unit, "6-2", "merged")

    # Assert
    assert key == "runner:retro:epic-6:6-2:merged"


def test_should_key_the_park_and_the_merge_of_one_story_differently():
    # Arrange
    unit = EPIC_6

    # Act
    keys = (retro_request_id(unit, "6-2", "parked"), retro_request_id(unit, "6-2", "merged"))

    # Assert
    assert keys[0] != keys[1]


def test_should_key_two_stories_that_both_ended_one_unit_differently():
    # Arrange
    unit = EPIC_6

    # Act
    keys = (retro_request_id(unit, "6-2", "merged"), retro_request_id(unit, "6-3", "merged"))

    # Assert
    assert keys[0] != keys[1]


def test_should_pick_the_newest_matching_retrospective_file_when_the_tree_holds_two():
    # Arrange
    paths = (
        ".ai-aftifacts/implementation-artifacts/epic-5-retro-2026-11-03.md",
        ".ai-aftifacts/implementation-artifacts/epic-5-retro-2026-11-06.md",
        ".ai-aftifacts/implementation-artifacts/epic-6-retro-2026-11-07.md",
    )

    # Act
    found = retro_file(EPIC_5, paths, DEFAULT_LAYOUT)

    # Assert
    assert found == ".ai-aftifacts/implementation-artifacts/epic-5-retro-2026-11-06.md"
