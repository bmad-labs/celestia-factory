from collections.abc import Iterable
from dataclasses import dataclass
from pathlib import PurePosixPath


@dataclass(frozen=True)
class BlueprintPart:
    """One Blueprint part: present when a file under the Blueprint folder matches one of `patterns`."""

    name: str
    patterns: tuple[str, ...]
    required: bool


# The folders follow the Protected Blueprint globs (AD-9); technical design may also sit in the
# architecture folder's `designs/`, and BMAD writes a spec as `SPEC.md`.
BLUEPRINT_PARTS = (
    BlueprintPart("intent", ("intent/**",), required=True),
    BlueprintPart("PRD", ("prds/**",), required=True),
    BlueprintPart("architecture", ("architecture/**",), required=True),
    BlueprintPart("technical design", ("design/**", "architecture/**/designs/**"), required=True),
    BlueprintPart("spec", ("**/SPEC.md",), required=False),
    BlueprintPart("Holdout Scenarios", ("holdouts/**",), required=False),
)


@dataclass(frozen=True)
class BlueprintCheck:
    """Names of the absent parts: `missing` refuses the start (FR-1), `optional_missing` only warns."""

    missing: tuple[str, ...]
    optional_missing: tuple[str, ...]


def check_blueprint(files: Iterable[str]) -> BlueprintCheck:
    """Check the Blueprint from the paths of its files, relative to the Blueprint folder with `/`."""
    paths = [PurePosixPath(file) for file in files]
    absent = [
        part
        for part in BLUEPRINT_PARTS
        if not any(path.full_match(pattern) for path in paths for pattern in part.patterns)
    ]
    return BlueprintCheck(
        tuple(part.name for part in absent if part.required),
        tuple(part.name for part in absent if not part.required),
    )
