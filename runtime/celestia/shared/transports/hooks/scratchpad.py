"""The Claude Code scratchpad root: `<tempdir>/claude-<uid>`.

The hook is Claude Code's own child, so both read the same `TMPDIR`; when it is unset, macOS answers
`/private/tmp`, the root the 2026-12-06 run observed.
"""

import os
import tempfile
from pathlib import Path


def root() -> Path:
    """The folder Claude Code keeps its session folders under, resolved for the guard's prefix test."""
    return Path(tempfile.gettempdir()).resolve() / f"claude-{os.getuid()}"
