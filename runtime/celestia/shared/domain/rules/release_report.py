"""Which work units are ready for a Release report (FR-13): every Story of the unit is `done`.

`done` is BMAD's own status, read from the Story spec on `staging`, and only the merge sets it (AD-11).
"""

from collections.abc import Sequence

from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit

DONE = "done"


def ready_units(units: Sequence[WorkUnit], stories: Sequence[Story]) -> list[WorkUnit]:
    """Every unit whose Stories are all `done`, in the plan's build order.

    A unit with no Story is not ready: nothing was built for it. `stories` arrives in the plan's one
    global build order, so the first Story of a unit fixes where that unit answers.
    """
    known = {unit.id: unit for unit in units}
    by_unit: dict[str, list[Story]] = {}
    for story in stories:
        if story.unit in known:
            by_unit.setdefault(story.unit, []).append(story)
    ready: list[WorkUnit] = []
    answered: set[str] = set()
    for story in stories:
        unit = known.get(story.unit)
        if unit is None or unit.id in answered:
            continue
        answered.add(unit.id)
        if all(member.status == DONE for member in by_unit[unit.id]):
            ready.append(unit)
    return ready
