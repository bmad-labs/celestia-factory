"""AD-20: whether a Story is the last of its work unit, so the next plan can start early (Story 6.5).

The plan lists every Story of both flows in one build order, so the Stories after this one are the ones
the Factory builds next. When no later Story belongs to the same unit, nothing is left to plan for that
unit and the next unit's plan is due. A Story the plan does not hold answers False: its unit is unknown,
and a notice for it would name a unit the plan never had.
"""

import hashlib
from collections.abc import Sequence

from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit

NEXT_UNIT = "runner:next-unit"
PATH_DIGEST = 12


def last_story_of_unit(story_id: str, stories: Sequence[Story]) -> bool:
    """True when `story_id` is the plan's last Story of its work unit; False when the plan lacks it."""
    index = next((place for place, story in enumerate(stories) if story.id == story_id), None)
    if index is None:
        return False
    unit = stories[index].unit
    return all(story.unit != unit for story in stories[index + 1 :])


def next_unit_request_id(unit: WorkUnit) -> str:
    """The key of that unit's look-ahead item: its id and a short digest of its path.

    The path is what a re-plan changes, so the digest is what tells a new plan of the same unit from the
    plan the PO was already asked for. `request_id` must differ between two different items, or the store
    refuses the second with `CF104` and the PO keeps the stale one.
    """
    digest = hashlib.sha256(unit.path.encode("utf-8")).hexdigest()[:PATH_DIGEST]
    return f"{NEXT_UNIT}:{unit.id}:{digest}"
