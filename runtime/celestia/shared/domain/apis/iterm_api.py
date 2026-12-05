from typing import Protocol

from celestia.shared.domain.types.iterm_tmux_settings import ItermTmuxSettings


class ItermApi(Protocol):
    """iTerm2 on the User's Mac, driven by AppleScript from the `celestia` CLI only (D26)."""

    def open_window(self, command: str) -> str | None:
        """Open a window with the default profile that runs `command`.

        Returns None when the window opened; else the reason in plain words. Raises `CF613` when iTerm2
        refuses the script, does not answer in time, or `osascript` is missing.
        """
        ...

    def window_open(self) -> bool | None:
        """True when an iTerm2 window exists, False when none does, None when the probe cannot answer.

        The probe asks the running process through `System Events` with a short bound, so a check never
        launches iTerm2 and never stalls the command; the caller opens on None rather than guess.
        """
        ...

    def tmux_settings(self) -> ItermTmuxSettings:
        """Read the two tmux settings D26 needs and the app's version.

        A read only: the CLI never writes an iTerm2 setting. A key iTerm2 answers nothing for is None.
        """
        ...
