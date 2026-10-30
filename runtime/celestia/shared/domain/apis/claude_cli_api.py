from typing import Protocol


class ClaudeCliApi(Protocol):
    """The Factory-owned Claude Code install, `~/.celestia/tools/claude/<version>/claude` (AD-22)."""

    def binary(self, pin: str) -> str:
        """The path of the install for version `pin`."""
        ...

    def version(self, pin: str) -> str | None:
        """The version the install for `pin` reports; None when it is missing, fails or does not answer."""
        ...
