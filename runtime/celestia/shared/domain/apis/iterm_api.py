from typing import Protocol

from celestia.shared.domain.types.iterm_tmux_settings import ItermTmuxSettings


class ItermApi(Protocol):
    """iTerm2 on the User's Mac, driven by AppleScript from the `celestia` CLI only (D26)."""

    def open_window(self, command: str) -> str | None:
        """Open a window with the default profile that runs `command`.

        Returns None when the window opened; else the reason in plain words.
        """
        ...

    def window_open(self) -> bool:
        """True when an iTerm2 window exists.

        The probe asks the running process through `System Events`, so a check never launches iTerm2 as a
        side effect; a probe that cannot answer is False, never an error.
        """
        ...

    def tmux_settings(self) -> ItermTmuxSettings:
        """Read the two tmux settings D26 needs and the app's version.

        A read only: the CLI never writes an iTerm2 setting. A key iTerm2 answers nothing for is None.
        """
        ...
