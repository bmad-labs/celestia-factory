"""AD-23 Plan row: the paths a Plan PR carries, and nothing else.

A path outside this list is refused `CF412`, and the message names it, because its remedy is to move that
change to a Story PR — not to ask the User for another approval.
"""

from collections.abc import Sequence
from pathlib import PurePosixPath

from celestia.shared.domain.types.product_layout import ProductLayout


def plan_pr_only(paths: Sequence[str], layout: ProductLayout) -> str | None:
    """`None` when every path is a Plan path, else the first path that is not; the folders are `[layout]`'s."""
    globs = layout.plan_paths
    return next((path for path in paths if not _matches(path, globs)), None)


def _matches(path: str, globs: Sequence[str]) -> bool:
    candidate = PurePosixPath(path)
    return any(candidate.full_match(glob) for glob in globs)
