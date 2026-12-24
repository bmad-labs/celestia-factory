from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from pathlib import PurePosixPath

from celestia.shared.domain.types.product_layout import BlueprintPart, join, literal_prefix


@dataclass(frozen=True)
class BlueprintCheck:
    """Names of the absent parts: `missing` refuses the start (FR-1), `optional_missing` only warns."""

    missing: tuple[str, ...]
    optional_missing: tuple[str, ...]


def listing_roots(parts: Iterable[BlueprintPart]) -> tuple[str, ...]:
    """The repo folders to list so every part glob can match: each glob's literal prefix, once.

    A prefix below another is dropped, so the default layout lists the planning folder alone and a part
    outside it adds its own folder.
    """
    roots: list[str] = []
    for prefix in sorted({literal_prefix(glob) for part in parts for glob in part.globs}):
        if not any(root == "." or prefix == root or prefix.startswith(f"{root}/") for root in roots):
            roots.append(prefix)
    return tuple(roots)


def repo_files(listings: Mapping[str, list[str] | None]) -> list[str]:
    """The repo-relative paths of each listed root's files; a root that is not a folder adds none."""
    return [join(root, file) for root, files in listings.items() for file in files or ()]


def check_blueprint(files: Iterable[str], parts: Iterable[BlueprintPart]) -> BlueprintCheck:
    """Check the Blueprint from repo-relative file paths with `/` against the layout's part globs."""
    paths = [PurePosixPath(file) for file in files]
    absent = [
        part for part in parts if not any(path.full_match(glob) for path in paths for glob in part.globs)
    ]
    return BlueprintCheck(
        tuple(part.name for part in absent if part.required),
        tuple(part.name for part in absent if not part.required),
    )
