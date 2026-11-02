"""The branch a worktree is on, read from its own `.git` (AD-9).

The Protected Files hook decides from local data, so the branch comes from the worktree on disk, not
from the runner. A worktree whose `.git` cannot be read answers `""`, and the guard then keeps the
Role's own row.
"""

from pathlib import Path

GITDIR = "gitdir: "
HEAD_REF = "ref: refs/heads/"


def read(worktree: Path) -> str:
    """The worktree's branch, or `""` for a detached HEAD or a `.git` that does not read."""
    try:
        head = _head_file(worktree).read_text(encoding="utf-8").strip()
    except OSError, UnicodeDecodeError:
        return ""
    return head.removeprefix(HEAD_REF) if head.startswith(HEAD_REF) else ""


def _head_file(worktree: Path) -> Path:
    """The `HEAD` of the worktree: `.git/HEAD` in a clone, or the gitdir a linked worktree points at."""
    dot_git = worktree / ".git"
    if dot_git.is_dir():
        return dot_git / "HEAD"
    pointer = dot_git.read_text(encoding="utf-8").strip()
    if not pointer.startswith(GITDIR):
        raise OSError(f"{dot_git} is not a gitdir pointer")
    gitdir = Path(pointer.removeprefix(GITDIR))
    return (gitdir if gitdir.is_absolute() else worktree / gitdir) / "HEAD"
