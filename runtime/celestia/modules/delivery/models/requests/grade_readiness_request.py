from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class GradeReadinessRequest:
    """One readiness grade: why it runs, the Blueprint to read, and, after a merge, the grade it replaces.

    `blueprint` is the start's path below the repo root, the base of the default part globs; None reads
    the `[layout]` parts, which is the only Blueprint a merge grade has.
    """

    trigger: str
    blueprint: Path | None = None
    previous: str | None = None
    merge_pr: int | None = None
