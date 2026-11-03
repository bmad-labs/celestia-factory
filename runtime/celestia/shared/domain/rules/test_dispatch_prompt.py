import pytest

from celestia.shared.domain.rules.dispatch_prompt import (
    EPICS,
    QUICK_UNIT,
    SPEC,
    dispatch_prompt,
)

FIRST_LINE = "Load the factory-dev skill and follow its boot read order."
QUICK_FOLDER = ".ai-aftifacts/specs/spec-add-login"


def test_should_start_with_the_dev_skill_line_when_a_prompt_is_built():
    # Arrange
    given = ("project", "4-3", None, EPICS)

    # Act
    prompt = dispatch_prompt(*given)

    # Assert
    assert prompt.splitlines()[0] == FIRST_LINE


@pytest.mark.parametrize(
    ("flow", "story_id", "unit_path", "named"),
    [
        (
            "project",
            "4-3",
            EPICS,
            ["`bmad-build-auto`", "`4-3`", "`### Story 4.3`", f"`{EPICS}`"],
        ),
        (
            "project",
            "12-7",
            EPICS,
            ["`bmad-build-auto`", "`12-7`", "`### Story 12.7`"],
        ),
        (
            "quick",
            "add-login.1",
            QUICK_UNIT,
            ["`bmad-build-auto`", f"`{QUICK_FOLDER}/`", "`add-login.1`"],
        ),
    ],
)
def test_should_name_the_plan_when_a_first_run_is_dispatched(flow, story_id, unit_path, named):
    # Arrange
    given = (flow, story_id, None, unit_path)

    # Act
    prompt = dispatch_prompt(*given)

    # Assert
    missing = [step for step in named if step not in prompt.splitlines()[1]]
    assert missing == []


def test_should_name_the_plan_folder_when_a_quick_plan_entry_holds_a_spec_file():
    # Arrange
    given = ("quick", "add-login.1", None, "specs/2026-11-02-quick/SPEC.md")

    # Act
    prompt = dispatch_prompt(*given)

    # Assert
    assert prompt.splitlines()[1] == (
        "Run `bmad-build-auto` in `specs/2026-11-02-quick/` for Story `add-login.1`."
    )


def test_should_name_the_existing_spec_when_a_later_run_is_dispatched():
    # Arrange
    given = ("project", "4-3", SPEC, EPICS)

    # Act
    prompt = dispatch_prompt(*given)

    # Assert
    assert prompt.splitlines()[1] == f"Run `bmad-build-auto` on the story spec `{SPEC}`."


def test_should_name_the_spec_and_not_the_plan_when_a_later_quick_run_is_dispatched():
    # Arrange
    given = ("quick", "add-login.1", SPEC, QUICK_UNIT)

    # Act
    prompt = dispatch_prompt(*given)

    # Assert
    assert (SPEC in prompt, EPICS in prompt, QUICK_UNIT in prompt) == (True, False, False)
