from typing import Protocol


class PowerApi(Protocol):
    """The Mac's power: the `caffeinate` holder and the battery reading (04-egress-api/macos-host.md)."""

    def hold_awake(self, pid: int) -> None:
        """Run `caffeinate -i -m -s -w <pid>` unless one already runs; it ends when `pid` ends."""
        ...

    def release_awake(self) -> None:
        """Stop the holder; nothing to stop is not an error."""
        ...

    def on_battery(self) -> bool:
        """True when the Mac draws from `Battery Power`."""
        ...
