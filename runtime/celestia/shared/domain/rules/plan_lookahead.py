"""AD-20, AD-23: whether a Story is the last of its work unit, and the per-unit item key.

The look-ahead (Story 6.5) and the retrospective edge (Story 6.3) both ask `last_story_of_unit`, and both
keys name the unit and a digest of its path. When no later Story belongs to the same unit, nothing is left
to plan for that unit and the next unit's plan is due. A Story the plan does not hold answers False: its
unit is unknown, and a notice for it would name a unit the plan never had.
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
    """The key of that unit's look-ahead item: its id and a short digest of its path."""
    return unit_key(NEXT_UNIT, unit)


def unit_key(prefix: str, unit: WorkUnit) -> str:
    """A per-unit item key: its id and a short digest of its path, behind the caller's prefix.

    The path is what a re-plan changes, so the digest is what tells a new plan of the same unit from the
    plan the Agent was already asked about. `request_id` must differ between two different items, or the
    store refuses the second with `CF104` and the Agent keeps the stale one.
    """
    return f"{prefix}:{unit.id}:{unit_digest(unit)}"


def unit_digest(unit: WorkUnit) -> str:
    """The short digest of a unit's path that tells one plan of it from the next."""
    return hashlib.sha256(unit.path.encode("utf-8")).hexdigest()[:PATH_DIGEST]
