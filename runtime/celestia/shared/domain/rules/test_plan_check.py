import pytest

from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.rules.plan_check import plan_problem


def _work_unit(unit_id: str, flow: str | None = None) -> WorkUnit:
    return WorkUnit(
        id=unit_id,
        flow=flow or ("project" if unit_id.startswith("epic-") else "quick"),
        path=f".ai-aftifacts/{unit_id}.md",
        reason="One reason for the flow.",
    )


def _story(story_id: str, unit: str, depends_on: tuple[str, ...] = ()) -> Story:
    return Story(
        id=story_id,
        unit=unit,
        title="A Story",
        kind="feature",
        depends_on=depends_on,
        touches=("src/**",),
        blueprint_refs=(),
        order=0,
        spec_file=None,
    )


@pytest.mark.parametrize(
    ("units", "stories", "expected"),
    [
        (("epic-1",), [_story("1-1", "epic-1")], None),
        (
            ("epic-1", "spec-reset"),
            [
                _story("1-1", "epic-1"),
                _story("1-2", "epic-1", ("1-1",)),
                _story("reset.1", "spec-reset", ("1-2",)),
            ],
            None,
        ),
        (
            ("epic-1",),
            [
                _story("1-1", "epic-1"),
                _story("1-2", "epic-1", ("1-1",)),
                _story("1-3", "epic-1", ("1-1",)),
                _story("1-4", "epic-1", ("1-2", "1-3")),
            ],
            None,
        ),
        (
            ("epic-1",),
            [_story("1-1", "epic-1"), _story("1-1", "epic-1")],
            "Story 1-1 is listed twice",
        ),
        (
            ("epic-1", "epic-1"),
            [_story("1-1", "epic-1")],
            "work unit epic-1 is listed twice",
        ),
        (
            ("epic-1",),
            [_story("1-1", "epic-2")],
            "Story 1-1 names work unit epic-2",
        ),
        (
            ("epic-1",),
            [_story("1-1", "epic-1"), _story("1-2", "epic-1", ("9-9",))],
            "Story 1-2 depends on 9-9",
        ),
        (
            ("epic-1",),
            [_story("1-1", "epic-1", ("1-2",)), _story("1-2", "epic-1", ("1-1",))],
            "dependency cycle 1-1 -> 1-2 -> 1-1",
        ),
        (
            ("epic-1",),
            [_story("1-1", "epic-1", ("1-1",))],
            "dependency cycle 1-1 -> 1-1",
        ),
        (
            ("epic-1",),
            [_story("1-1", "epic-1", ("1-2",)), _story("1-2", "epic-1")],
            "Story 1-1 depends on 1-2, which the plan lists after it",
        ),
        (
            ("spec-reset",),
            [_story("1-1", "spec-reset")],
            "Story 1-1 does not match the quick flow",
        ),
        (
            ("epic-1",),
            [_story("reset.1", "epic-1")],
            "Story reset.1 does not match the project flow",
        ),
        (
            ("epic-1",),
            [_story("2-1", "epic-1")],
            "Story 2-1 has epic number 2",
        ),
        (
            ("spec-reset",),
            [_story("reset.1", "spec-reset", ("reset.1",))],
            "dependency cycle reset.1 -> reset.1",
        ),
    ],
)
def test_should_answer_the_plan_problem_when_the_plan_is_checked(units, stories, expected):
    # Arrange
    work_units = [_work_unit(unit) for unit in units]

    # Act
    problem = plan_problem(work_units, stories)

    # Assert
    if expected is None:
        assert problem is None
    else:
        assert problem is not None
        assert expected in problem


@pytest.mark.parametrize(
    ("unit", "expected"),
    [
        (_work_unit("epic-1", "quick"), "work unit epic-1 does not match the quick flow"),
        (_work_unit("spec-reset", "project"), "work unit spec-reset does not match the project flow"),
    ],
)
def test_should_name_the_unit_and_its_flow_when_the_id_form_disagrees_with_the_flow(unit, expected):
    # Arrange
    work_units = [unit]
    stories = []

    # Act
    problem = plan_problem(work_units, stories)

    # Assert
    assert problem is not None
    assert expected in problem
