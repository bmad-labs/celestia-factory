from typing import Protocol


class ClipboardApi(Protocol):
    """The User's pasteboard, read only by `celestia login --clipboard` (04-egress-api/macos-host.md)."""

    def read(self) -> str | None:
        """The clipboard text unchanged, `""` when empty, or None when unreadable.

        The value is never logged, stored, or put in an error message.
        """
        ...
