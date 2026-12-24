"""Does one plan index hold together? Every rule that spans more than one plan entry.

The reader reports the first problem and refuses the plan; a sound plan answers None.
"""

import re
from collections.abc import Iterable, Sequence

from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit

EPIC_UNIT = re.compile(r"^epic-[1-9][0-9]*$")
SPEC_UNIT = re.compile(r"^spec-[a-z0-9][a-z0-9-]*$")
PROJECT_STORY = re.compile(r"^([1-9][0-9]*)-[1-9][0-9]*$")
QUICK_STORY = re.compile(r"^[a-z0-9][a-z0-9-]*\.[A-Za-z0-9][A-Za-z0-9._-]*$")


def plan_problem(work_units: Sequence[WorkUnit], stories: Sequence[Story]) -> str | None:
    """The first rule the plan breaks, named in one line; None when the plan is sound."""
    repeated_unit = _repeated(unit.id for unit in work_units)
    if repeated_unit is not None:
        return f"work unit {repeated_unit} is listed twice; keep one entry per work unit"
    for unit in work_units:
        if not _unit_matches_flow(unit):
            return (
                f"work unit {unit.id} does not match the {unit.flow} flow; a project unit is "
                "epic-<N> and a quick unit is spec-<slug>"
            )
    repeated_story = _repeated(story.id for story in stories)
    if repeated_story is not None:
        return f"Story {repeated_story} is listed twice; keep one entry per Story"
    flows = {unit.id: unit.flow for unit in work_units}
    unknown_unit = next((story for story in stories if story.unit not in flows), None)
    if unknown_unit is not None:
        return (
            f"Story {unknown_unit.id} names work unit {unknown_unit.unit}, which the plan does not "
            "list; add the work unit or fix the Story"
        )
    for story in stories:
        flow = flows[story.unit]
        if not _story_matches_flow(story.id, flow):
            return (
                f"Story {story.id} does not match the {flow} flow of {story.unit}; a project Story "
                "is <epic>-<story> and a quick Story is <spec-slug>.<id>"
            )
        epic = _epic_number(story.id)
        if flow == "project" and epic != story.unit.removeprefix("epic-"):
            return (
                f"Story {story.id} has epic number {epic}, but its work unit is {story.unit}; "
                "fix the id or the unit"
            )
    order = {story.id: position for position, story in enumerate(stories)}
    for story in stories:
        missing = next((needed for needed in story.depends_on if needed not in order), None)
        if missing is not None:
            return f"Story {story.id} depends on {missing}, which the plan does not list; fix depends_on"
    cycle = _cycle(stories, order)
    if cycle is not None:
        return f"dependency cycle {' -> '.join(cycle)}; remove one dependency on it"
    for story in stories:
        late = next((needed for needed in story.depends_on if order[needed] > order[story.id]), None)
        if late is not None:
            return (
                f"Story {story.id} depends on {late}, which the plan lists after it; move {late} "
                f"before {story.id}"
            )
    return None


def _unit_matches_flow(unit: WorkUnit) -> bool:
    pattern = SPEC_UNIT if unit.flow == "quick" else EPIC_UNIT
    return pattern.match(unit.id) is not None


def _story_matches_flow(story_id: str, flow: str) -> bool:
    pattern = QUICK_STORY if flow == "quick" else PROJECT_STORY
    return pattern.match(story_id) is not None


def _epic_number(story_id: str) -> str:
    return story_id.split("-", 1)[0]


def _repeated(ids: Iterable[str]) -> str | None:
    seen: set[str] = set()
    for identifier in ids:
        if identifier in seen:
            return identifier
        seen.add(identifier)
    return None


def _cycle(stories: Sequence[Story], order: dict[str, int]) -> list[str] | None:
    """One cycle as the ids to walk and the id it returns to, or None when the graph is acyclic."""
    settled: set[str] = set()

    def walk(story_id: str, path: list[str]) -> list[str] | None:
        path.append(story_id)
        for needed in stories[order[story_id]].depends_on:
            if needed in path:
                return [*path[path.index(needed) :], needed]
            if needed not in settled:
                found = walk(needed, path)
                if found is not None:
                    return found
        path.pop()
        settled.add(story_id)
        return None

    for story in stories:
        if story.id not in settled:
            found = walk(story.id, [])
            if found is not None:
                return found
    return None
