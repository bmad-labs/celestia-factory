"""AD-23 Retro row: the paths a Retro PR carries, and nothing else.

A path outside this list is refused `CF412`, and the message names it, because its remedy is to keep that
change out of the Retro PR. A Retro PR also changes at least one retrospective document that is still in
its head tree, and it never deletes `sprint-status.yaml`: the status line alone does not make a
retrospective, and a deleted document is not a retrospective either.

The PR also names the work unit it ends: its branch does, and the document it carries does, so a merge
request that leaves `work_unit` out still starts the Epic restart.
"""

import re
from collections.abc import Sequence
from pathlib import PurePosixPath

from celestia.shared.domain.constants.branches import RETRO_BRANCH_PREFIX
from celestia.shared.domain.rules.protected_path import (
    DM_RETRO_DOCUMENTS,
    DM_RETRO_OUTPUTS,
    DM_SPRINT_STATUS,
)

RETRO_OUTPUTS = DM_RETRO_OUTPUTS
RETRO_DOCUMENTS = DM_RETRO_DOCUMENTS
NO_RETRO_DOCUMENT = "no retrospective document"
# The unit id the plan and the restart use: `epic-<N>` or `spec-<slug>` (AD-6).
UNIT = re.compile(r"^(epic-[1-9][0-9]*|spec-[a-z0-9][a-z0-9-]*)$")
# A project-flow document is `epic-<N>-retro-<date>.md`; a quick unit keeps `RETROSPECTIVE.md` in its folder.
EPIC_DOCUMENT = re.compile(r"^\.ai-aftifacts/implementation-artifacts/epic-([1-9][0-9]*)-retro-[^/]+\.md$")
SPEC_DOCUMENT = re.compile(r"^\.ai-aftifacts/specs/([a-z0-9][a-z0-9-]*)/RETROSPECTIVE\.md$")


def retro_pr_only(paths: Sequence[str], tree: Sequence[str]) -> str | None:
    """`None` when the change is a valid Retro output; else the path or fact to refuse.

    `paths` are the PR's changed paths and `tree` is every file its head commit holds. A changed document
    the head no longer holds is a deletion and is refused; so is a deleted `sprint-status.yaml`. A quick
    unit has no `sprint-status.yaml` at all, so its Retro PR passes without one.
    """
    offender = next((path for path in paths if not _matches(path, RETRO_OUTPUTS)), None)
    if offender is not None:
        return offender
    documents = [path for path in paths if _matches(path, RETRO_DOCUMENTS)]
    kept = next((path for path in documents if path in tree), None)
    if kept is None:
        return documents[0] if documents else next(iter(paths), NO_RETRO_DOCUMENT)
    if DM_SPRINT_STATUS in paths and DM_SPRINT_STATUS not in tree:
        return DM_SPRINT_STATUS
    return None


def retro_unit(branch: str, paths: Sequence[str]) -> str | None:
    """The work unit a Retro PR ends: its branch name, else the retrospective document it carries.

    None when neither names a unit the plan can hold, so the merge path can refuse before it merges.
    """
    named = branch.removeprefix(RETRO_BRANCH_PREFIX) if branch.startswith(RETRO_BRANCH_PREFIX) else ""
    if UNIT.fullmatch(named):
        return named
    for path in paths:
        if match := EPIC_DOCUMENT.fullmatch(path):
            return f"epic-{match.group(1)}"
        if match := SPEC_DOCUMENT.fullmatch(path):
            return f"spec-{match.group(1)}"
    return None


def _matches(path: str, globs: tuple[str, ...]) -> bool:
    candidate = PurePosixPath(path)
    return any(candidate.full_match(glob) for glob in globs)
