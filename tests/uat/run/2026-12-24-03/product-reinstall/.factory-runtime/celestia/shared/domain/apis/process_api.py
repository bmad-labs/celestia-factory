from typing import Protocol


class ProcessApi(Protocol):
    """Signals and the process tree of one session, for the stop sequence (AD-1)."""

    def terminate(self, pid: int) -> None:
        """Send SIGTERM; a pid that is already gone is not an error."""
        ...

    def kill(self, pid: int) -> None:
        """Send SIGKILL; a pid that is already gone is not an error."""
        ...

    def pid_alive(self, pid: int) -> bool | None:
        """True while `ps` lists the pid, False when it is gone, None when `ps` did not answer."""
        ...

    def children(self, pid: int) -> list[int]:
        """The direct children of `pid`; empty when it runs none or is gone."""
        ...

    def rss_mb(self, pid: int) -> int | None:
        """The resident memory of `pid` in whole megabytes, or None when the process is gone."""
        ...

    def command_of(self, pid: int) -> str | None:
        """The command line of `pid`, or None when it is gone or `ps` cannot read it."""
        ...

    def age_seconds(self, pid: int) -> int | None:
        """How long `pid` has run, in seconds; None when it is gone or `ps` cannot read it."""
        ...
