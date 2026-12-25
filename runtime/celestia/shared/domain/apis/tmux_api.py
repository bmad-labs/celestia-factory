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

    def new_window(self, name: str, cwd: Path, argv: Sequence[str], session_id: str) -> TmuxWindow:
        """Open `argv` in a pane of tab `name`, in `cwd`, and mark the pane with `session_id`."""
        ...

    def open_placeholder(self, tab: str, text: str) -> None:
        """Create an empty tab that says why it is empty; the first Agent of that tab replaces it.

        The pane carries the `@celestia-placeholder` option, so another process (the runner) finds it.
        """
        ...

    def placeholders(self) -> tuple[str, ...]:
        """Every pane that carries the `@celestia-placeholder` option; `()` when the session does not run."""
        ...

    def panes_with_sessions(self) -> tuple[tuple[str, str, int], ...]:
        """Every pane, the session its option names (or ``) and its pid; `()` when none runs."""
        ...

    def close_session_pane(self, pane_id: str, session_id: str, pid: int | None = None) -> bool:
        """Close the pane of an ended session; False when it is gone or belongs to another session."""
        ...

    def print_pane_end(self, pane_id: str, session_id: str, line: str, pid: int | None = None) -> bool:
        """Keep the pane and print `line`; False when it is gone, or another session's and not `pid`'s."""
        ...

    def view_attached(self) -> bool:
        """True when an iTerm2 control client is attached, so `open` must not add a second window."""
        ...

    def name_tabs_after_windows(self) -> None:
        """Make iTerm2 label each tab with its tmux window name, so the tabs read `Factory` and `Labs`.

        The options are set on the private `celestia` server, so a session made before an upgrade is
        fixed too. A refusal is ignored: a tab title must never cost the view.
        """
        ...

    def windows(self) -> list[TmuxWindowState]:
        """Every pane of the `factory` session; `[]` when the session does not run."""
        ...

    def end_session(self) -> bool:
        """Close the `factory` session and its server; False when they are already gone."""
        ...

    def kill_window(self, window_id: str) -> bool:
        """Close the pane; False when it is already gone, so a caller can tell a closed tab from a failure."""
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
        """Clear whatever sits on the prompt row, before and behind the cursor (Ctrl-U, Ctrl-K)."""
        ...

    def press_enter(self, window_id: str) -> None:
        """Press Enter alone, for a typed line that is still sitting in the prompt."""
        ...
