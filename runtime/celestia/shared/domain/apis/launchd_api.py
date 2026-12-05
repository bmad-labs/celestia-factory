from dataclasses import dataclass
from pathlib import Path
from typing import Protocol


@dataclass(frozen=True)
class LaunchdJob:
    """A launchd `KeepAlive` agent: one program, its logs, its `PATH` and any extra environment."""

    label: str
    program_arguments: tuple[str, ...]
    standard_out: Path
    standard_error: Path
    path: str
    # launchd hands a job no shell environment, so a variable the runner needs must be set here.
    environment: tuple[tuple[str, str], ...] = ()


class LaunchdApi(Protocol):
    def write_plist(self, job: LaunchdJob) -> Path:
        """Write the job's property list into the LaunchAgents folder; return its path."""
        ...

    def restart(self, label: str, plist: Path) -> None:
        """Boot the job out when it is loaded, then bootstrap it from `plist` in the User's GUI domain."""
        ...

    def reload_after_exit(self, label: str, plist: Path) -> None:
        """Reload the job from `plist` after the calling runner exits; the call returns at once.

        One detached child asks this process to stop, waits for it, then boots the job out and back in.
        A runner that reloaded its own job inline would boot out the process making the call, and launchd
        could start the new job before the old one released the socket.
        """
        ...

    def bootout(self, label: str) -> None:
        """Unload the job so `KeepAlive` cannot start the runner again; `celestia stop` only."""
        ...

    def is_loaded(self, label: str) -> bool:
        """True while launchd knows the label; `celestia status` asks before it calls a quiet Factory stopped."""
        ...
