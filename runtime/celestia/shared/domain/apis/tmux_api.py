from collections.abc import Sequence
from pathlib import Path
from typing import Protocol

from celestia.shared.domain.types.tmux_window import TmuxWindow
from celestia.shared.domain.types.tmux_window_state import TmuxWindowState


class TmuxApi(Protocol):
    """The Factory's private tmux server `-L celestia`, session `factory` (AD-1)."""

    def has_session(self) -> bool:
        """True when the `factory` session runs; False also when tmux itself does not run."""
        ...

    def ensure_session(self) -> None:
        """Start the server and the `factory` session when they are not running."""
        ...

    def new_window(self, name: str, cwd: Path, argv: Sequence[str]) -> TmuxWindow:
        """Open a window named `name` that runs `argv` directly, in `cwd`."""
        ...

    def windows(self) -> list[TmuxWindowState]:
        """Every window of the `factory` session; `[]` when the session does not run."""
        ...

    def kill_window(self, window_id: str) -> None: ...
