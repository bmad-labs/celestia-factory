from collections.abc import Sequence
from datetime import datetime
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

    def end_session(self) -> bool:
        """Close the `factory` session and its server; False when they are already gone."""
        ...

    def kill_window(self, window_id: str) -> bool:
        """Close the window; False when it is already gone, so a caller can tell a closed tab from a failure."""
        ...

    def last_client_activity(self) -> datetime | None:
        """When a human last pressed a key in the `factory` session; None when no one watches it."""
        ...

    def pane_in_mode(self, window_id: str) -> bool:
        """True when the pane scrolls or copies, so typed keys would not reach the prompt."""
        ...

    def prompt_text(self, window_id: str) -> str:
        """The pane's last lines as shown, SGR colour codes kept, so the prompt line can be read."""
        ...

    def pane_tail(self, window_id: str) -> str:
        """The pane's last lines as plain text, for the crash report of a window that ended."""
        ...

    def type_text(self, window_id: str, text: str) -> None:
        """Type `text` literally into the pane, with no Enter."""
        ...

    def press_key(self, window_id: str, key: str) -> None:
        """Press one named key, such as `Tab`."""
        ...

    def clear_line(self, window_id: str) -> None:
        """Clear whatever sits on the prompt line (Ctrl-U)."""
        ...

    def press_enter(self, window_id: str) -> None:
        """Press Enter alone, for a typed line that is still sitting in the prompt."""
        ...

    def send_keys(self, window_id: str, text: str) -> None:
        """Type `text` into the pane literally, then press Enter."""
        ...
