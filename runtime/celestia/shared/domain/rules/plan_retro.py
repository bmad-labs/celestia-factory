"""AD-23 Retro row: the `bmad-retrospective` argument, the unit before this one, and the item key (Story 6.3).

`factory-plan.yaml` lists the work units in run order, so the unit before this one is the unit whose
retrospective this run reads first. BMAD keeps a project unit's retrospective in a dated
`epic-<N>-retro-*.md` under the implementation artifacts and a quick unit's in a fixed
`RETROSPECTIVE.md` in its spec folder. Both forms reach `-H`: an Epic number for a project unit, the spec
folder path for a quick one.
"""

import posixpath
from collections.abc import Sequence
from pathlib import PurePosixPath

from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.rules.story_spec import PROJECT_FLOW, QUICK_FLOW
from celestia.shared.domain.types.product_layout import ProductLayout, join

RETRO = "runner:retro"


def retro_request_id(unit: WorkUnit, story_id: str, ending: str) -> str:
    """The key of that unit's retrospective item: its id, the Story, the ending and nothing else.

    The Story is in the key because a re-plan can move the unit's end to another Story, and that Story's
    ending is a new retrospective. The ending is in the key because a parked Story can merge later. A
    repeated Story and ending, or a replayed merge, finds the item it already wrote.
    """
    return f"{RETRO}:{unit.id}:{story_id}:{ending}"


def retro_target(unit: WorkUnit) -> str:
    """The `-H` argument: the Epic number for a project unit, the spec folder path for a quick one."""
    if unit.flow == PROJECT_FLOW:
        return f"-H {unit.id.removeprefix('epic-')}"
    return f"-H {posixpath.dirname(unit.path)}"


def previous_unit(unit: WorkUnit, units: Sequence[WorkUnit]) -> WorkUnit | None:
    """The unit before this one in run order; None for the first, and for a unit the plan lacks."""
    index = next((place for place, entry in enumerate(units) if entry.id == unit.id), None)
    if index is None or index == 0:
        return None
    return units[index - 1]


def retro_document(unit: WorkUnit, layout: ProductLayout) -> str:
    """Where BMAD keeps that unit's retrospective: a glob for a project unit, a fixed path for a quick one.

    A project unit's id is `epic-<N>`, so its Epic number replaces the first `*` of `files.epic_retro`.
    """
    if unit.flow == QUICK_FLOW:
        return join(layout.specs, f"{unit.id}/{layout.files.retrospective}")
    number = unit.id.removeprefix("epic-")
    return join(layout.implementation_artifacts, layout.files.epic_retro.replace("*", number, 1))


def retro_file(unit: WorkUnit, paths: Sequence[str], layout: ProductLayout) -> str | None:
    """The newest path that unit's retrospective pattern matches, or None when the tree holds none."""
    pattern = retro_document(unit, layout)
    found = [path for path in paths if PurePosixPath(path).full_match(pattern)]
    return max(found, default=None)
