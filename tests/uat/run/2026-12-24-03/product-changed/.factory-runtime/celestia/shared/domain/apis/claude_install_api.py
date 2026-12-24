from typing import Protocol


class ClaudeInstallApi(Protocol):
    """The Factory-owned Claude Code install, `~/.celestia/tools/claude/<version>/` (AD-22).

    One folder per version, apart from the User's own install, so an upgrade installs beside the
    version a session still runs and a rollback points the pin back at the old folder.
    """

    def binary(self, pin: str) -> str:
        """The path of the install for version `pin`."""
        ...

    def installed(self, pin: str) -> bool:
        """True when `binary(pin)` is a real file of the Factory's own that answers the pinned version."""
        ...

    def install(self, pin: str) -> str:
        """Install version `pin` into its own folder and return the binary path.

        Raises `FactoryError` `CF605` when npm or the installed binary does not answer the pin.
        """
        ...

    def prune(self, pin: str) -> None:
        """Remove every install except `pin` and the one installed before it.

        A session started on the older pin may still read it, so that folder stays too. A folder that
        will not go is a warning, not a failed start.
        """
        ...
