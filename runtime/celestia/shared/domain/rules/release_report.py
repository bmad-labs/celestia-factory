"""Which work units are ready for a Release report (FR-13): every feature and fix Story is `done`.

`done` is BMAD's own status, read from the Story spec on `staging`, and only the merge sets it (AD-11).
A `kind: setup` Story never holds the report: it ends only when the User merges its Setup PR to `main`
(RD-11, AD-7). The retro's `last_story_of_unit` is a different fact and keeps its own trigger.
"""

from collections.abc import Sequence
from dataclasses import dataclass

from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit

DONE = "done"
SETUP = "setup"


@dataclass(frozen=True)
class ReadyUnit:
    """One ready unit and the setup Stories of it that are still open, in plan order."""

    unit: WorkUnit
    open_setup: tuple[Story, ...]


def ready_units(units: Sequence[WorkUnit], stories: Sequence[Story]) -> list[ReadyUnit]:
    """Every unit whose feature and fix Stories are all `done`, in the plan's build order.

    A unit with no non-setup Story is not ready: nothing was built for it. `stories` arrives in the
    plan's one global build order, so the first Story of a unit fixes where that unit answers, and the
    open setup Stories keep that order too.
    """
    known = {unit.id: unit for unit in units}
    by_unit: dict[str, list[Story]] = {}
    for story in stories:
        if story.unit in known:
            by_unit.setdefault(story.unit, []).append(story)
    ready: list[ReadyUnit] = []
    answered: set[str] = set()
    for story in stories:
        unit = known.get(story.unit)
        if unit is None or unit.id in answered:
            continue
        answered.add(unit.id)
        members = by_unit[unit.id]
        built = [member for member in members if member.kind != SETUP]
        if not built or not all(member.status == DONE for member in built):
            continue
        open_setup = tuple(member for member in members if member.kind == SETUP and member.status != DONE)
        ready.append(ReadyUnit(unit, open_setup))
    return ready
