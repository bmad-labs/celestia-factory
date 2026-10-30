from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from celestia.shared.domain.types.tmux_window import TmuxWindow


class TmuxApi(Protocol):
    """The Factory's private tmux server `-L celestia`, session `factory` (AD-1)."""

    def ensure_session(self) -> None:
        """Start the server and the `factory` session when they are not running."""
        ...

    def new_window(self, name: str, cwd: Path, argv: Sequence[str]) -> TmuxWindow:
        """Open a window named `name` that runs `argv` directly, in `cwd`."""
        ...

    def kill_window(self, window_id: str) -> None: ...
