from dataclasses import dataclass
from pathlib import Path

from celestia.shared.common.models.seedwork.command import Command


@dataclass(frozen=True)
class GradeReadinessCommand(Command):
    """Grade `staging` and write `grade.readiness` (FR-32).

    `control` sends `start` after the sync, with the Blueprint path the start named; `delivery` sends
    `merge` after a merge, with the grade it replaces and that merge's PR number, which the record holds
    only for a merge.
    """

    trigger: str
    blueprint: Path | None = None
    previous: str | None = None
    merge_pr: int | None = None
