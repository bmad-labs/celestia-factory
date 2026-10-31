"""AD-2: a session belongs to the Factory only with the marker its launch wrote."""

import posixpath
from pathlib import Path, PurePosixPath

from celestia.shared.domain.entities.session import Session


def marker_allows(env_marker: str | None, session_entry: Session | None) -> bool:
    """True when `FACTORY_SETTINGS_MARKER` is the marker of this session's launch.

    `session_entry` is the registry entry of the session id, or None when the launch has not written it
    yet: the window opens before the runner saves the entry, so an unknown id is allowed.
    """
    if not env_marker:
        return False
    if session_entry is None:
        return True
    return session_entry.marker == env_marker


def factory_worktree(cwd: str, celestia_root: Path) -> bool:
    """True when `cwd` is a Factory worktree, `<celestia_root>/<repo>/work/…` (AD-8)."""
    root = posixpath.normpath(str(celestia_root)).casefold().rstrip("/")
    working = posixpath.normpath(cwd).casefold()
    if not working.startswith(f"{root}/"):
        return False
    below = PurePosixPath(working[len(root) + 1 :])
    return len(below.parts) >= 2 and below.parts[1] == "work"
