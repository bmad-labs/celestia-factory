"""AD-23 Plan row: the paths a Plan PR carries, and nothing else.

A path outside this list is refused `CF412`, and the message names it, because its remedy is to move that
change to a Story PR — not to ask the User for another approval.
"""

from collections.abc import Sequence
from pathlib import PurePosixPath

from celestia.shared.domain.constants.branches import IMPLEMENTATION_ARTIFACTS, PLANNING_ARTIFACTS

SPECS_ROOT = ".ai-aftifacts/specs"
# The plan index: the one file the merge path edits, beside the files the PO writes.
PLAN_INDEX = f"{IMPLEMENTATION_ARTIFACTS}/factory-plan.yaml"


def plan_pr_only(
    paths: Sequence[str],
    planning_root: str = PLANNING_ARTIFACTS,
    implementation_root: str = IMPLEMENTATION_ARTIFACTS,
) -> str | None:
    """`None` when every path is a Plan path, else the first path that is not.

    The roots come from the BMAD config; the spec folder is literal, as Story 3.2 and the plan example
    write it.
    """
    globs = (
        f"{planning_root}/epics.md",
        f"{SPECS_ROOT}/**",
        f"{implementation_root}/sprint-status.yaml",
        f"{implementation_root}/epic-*-context.md",
        f"{implementation_root}/factory-plan.yaml",
    )
    return next((path for path in paths if not _matches(path, globs)), None)


def _matches(path: str, globs: Sequence[str]) -> bool:
    candidate = PurePosixPath(path)
    return any(candidate.full_match(glob) for glob in globs)
