"""The Claude Code scratchpad root: `<CLAUDE_CODE_TMPDIR or /tmp>/claude-<uid>`.

Claude Code 2.1.308 reads `CLAUDE_CODE_TMPDIR` and falls back to `/tmp`; it never reads `TMPDIR`
(BH F1, measured on the pinned binary). Both sides are resolved, so macOS `/var` and `/private/var`
compare equal.
"""

import os
from pathlib import Path

CLAUDE_TMPDIR = "CLAUDE_CODE_TMPDIR"
DEFAULT_TMPDIR = "/tmp"


def root() -> Path:
    """The folder Claude Code keeps its session folders under, resolved for the guard's prefix test."""
    return Path(os.environ.get(CLAUDE_TMPDIR) or DEFAULT_TMPDIR).resolve() / f"claude-{os.getuid()}"
