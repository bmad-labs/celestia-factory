from dataclasses import dataclass


@dataclass(frozen=True)
class TmuxWindowState:
    """One window of the `factory` session as `list-windows` prints it.

    `pane_dead` means the process in the pane ended, so the session is a crash when its window is still there.
    """

    window_id: str
    pane_pid: int
    pane_dead: bool
