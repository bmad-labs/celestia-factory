from typing import Protocol


class ItermApi(Protocol):
    """iTerm2 on the User's Mac, driven by AppleScript from the `celestia` CLI only (D26)."""

    def open_window(self, command: str) -> str | None:
        """Open a window with the default profile that runs `command`.

        Returns None when the window opened; else the reason in plain words.
        """
        ...
