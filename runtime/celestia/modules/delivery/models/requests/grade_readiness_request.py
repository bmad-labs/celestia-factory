from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class GradeReadinessRequest:
    """One readiness grade: why it runs, the Blueprint to read, and, after a merge, the grade it replaces.

    `blueprint` is the start's path below the repo root; None reads the canon
    `.ai-aftifacts/planning-artifacts`, which is the only path a merge grade has.
    """

    trigger: str
    blueprint: Path | None = None
    previous: str | None = None
    merge_pr: int | None = None
