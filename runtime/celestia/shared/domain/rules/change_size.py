"""FR-23, AD-13: how big a Story's change was, as the summary compares it with other Stories.

A Story's size is the lines it added and removed and the files those lines touch. The base is the
commit the branch grew from, so a diff against a moved `staging` never counts someone else's work.
"""

from collections.abc import Sequence
from dataclasses import dataclass

# A unified diff marks a line with `+` or `-`; the `+++`/`---` file headers are not lines of the change.
ADDED = "+"
REMOVED = "-"
HEADERS = ("+++", "---")


@dataclass(frozen=True)
class ChangeSize:
    """The size of one Story's change: its lines and its files."""

    lines: int
    files: int


def changed_lines(diff_text: str) -> int:
    """The added and removed lines of a unified diff, its file headers left out."""
    return sum(
        1 for line in diff_text.splitlines() if line[:1] in (ADDED, REMOVED) and not line.startswith(HEADERS)
    )


def change_size(diff_text: str, changed_paths: Sequence[str]) -> ChangeSize:
    """The diff's lines, and the files it names once each."""
    return ChangeSize(changed_lines(diff_text), len(set(changed_paths)))
