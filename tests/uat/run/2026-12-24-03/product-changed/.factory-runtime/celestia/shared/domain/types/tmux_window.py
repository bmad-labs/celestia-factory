from dataclasses import dataclass


@dataclass(frozen=True)
class TmuxWindow:
    """A new Agent window: its tmux id and the pid of the process in its pane."""

    window_id: str
    pane_pid: int
