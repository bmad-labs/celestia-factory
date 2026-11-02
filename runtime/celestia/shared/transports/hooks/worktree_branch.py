"""The branch a worktree is on, read from its own `.git` (AD-9).

The Protected Files hook decides from local data, so the branch comes from the worktree on disk, not
from the runner. The hook is given the session's cwd, which may be a subdirectory, so the reader walks
up to the nearest `.git` first. A path with no such root, a detached HEAD and a `.git` that does not
read all answer `""`, and the guard then keeps the Role's own row.
"""

from pathlib import Path

GITDIR = "gitdir: "
HEAD_REF = "ref: refs/heads/"


def read(worktree: Path) -> str:
    """The branch of the worktree that holds `worktree`, or `""` for a detached HEAD or no readable `.git`."""
    root = _root(worktree)
    if root is None:
        return ""
    try:
        head = _head_file(root).read_text(encoding="utf-8").strip()
    except OSError, UnicodeDecodeError:
        return ""
    return head.removeprefix(HEAD_REF) if head.startswith(HEAD_REF) else ""


def _root(path: Path) -> Path | None:
    """`path` or its nearest ancestor that holds a `.git`, which is the worktree root."""
    return next((folder for folder in (path, *path.parents) if (folder / ".git").exists()), None)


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
