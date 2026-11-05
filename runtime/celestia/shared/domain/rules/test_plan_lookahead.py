import pytest

from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.rules.plan_lookahead import last_story_of_unit


def _story(story_id: str, unit: str, order: int) -> Story:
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
    )


EPIC_6 = "epic-6"
EPIC_7 = "epic-7"
ONE_UNIT = [_story("6-1", EPIC_6, 1), _story("6-2", EPIC_6, 2), _story("6-3", EPIC_6, 3)]
TWO_UNITS = [_story("6-1", EPIC_6, 1), _story("6-2", EPIC_6, 2), _story("7-1", EPIC_7, 3)]
INTERLEAVED = [_story("6-1", EPIC_6, 1), _story("7-1", EPIC_7, 2), _story("6-2", EPIC_6, 3)]


@pytest.mark.parametrize(
    ("name", "stories", "story_id", "expected"),
    [
        ("the last Story of one unit", ONE_UNIT, "6-3", True),
        ("a middle Story of one unit", ONE_UNIT, "6-2", False),
        ("the only Story of a unit", ONE_UNIT[:1], "6-1", True),
        ("the unit's last Story before the next unit", TWO_UNITS, "6-2", True),
        ("a Story in the middle of its unit", INTERLEAVED, "6-1", False),
        ("the unit's last Story after an interleaved one", INTERLEAVED, "6-2", True),
        ("the last Story of the plan", INTERLEAVED, "7-1", True),
        ("an unknown Story", TWO_UNITS, "6-9", False),
        ("an empty plan", [], "6-1", False),
    ],
)
def test_should_answer_whether_the_story_ends_its_unit_when_the_plan_is_read(
    name, stories, story_id, expected
):
    # Arrange
    target = last_story_of_unit

    # Act
    result = target(story_id, stories)

    # Assert
    assert result is expected, name
