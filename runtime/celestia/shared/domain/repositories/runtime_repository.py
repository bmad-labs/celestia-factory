from collections.abc import Callable, Iterable
from pathlib import Path
from typing import Protocol

from celestia.shared.domain.entities.runtime_deploy import RuntimeDeploy


class RuntimeRepository(Protocol):
    """`~/.celestia/<repo>/runtime/<sha>/`: the locked deploy sessions run from, and its record.

    The record lives in `registry/runtime.json`: the SHA, its content digest and the time of the deploy.
    """

    def deployed(self) -> RuntimeDeploy | None:
        """The deploy a session may run, or None when nothing was deployed yet."""
        ...

    def install(
        self,
        sha: str,
        export: Callable[[Path], None],
        check: Callable[[Path], None],
        running_sha: str | None = None,
        keep: Iterable[str] | None = (),
    ) -> RuntimeDeploy:
        """Copy the tree `export` writes to `sha`, read-only, and record it once `check` accepts it.

        `export` writes the archive of the tree to the path it is given; `check` reads the staged copy and
        raises to refuse it. A refused or failed copy leaves the previous deploy and its record untouched.
        `keep` names every other tree a live session still runs, so the prune never deletes one.
        """
        ...

    def try_out(self, sha: str, export: Callable[[Path], None], check: Callable[[Path], None]) -> None:
        """Run `check` on a copy of the tree and drop the copy; nothing is deployed or recorded."""
        ...

    def use(self, sha: str) -> RuntimeDeploy | None:
        """Record a tree that is still on disk as the deploy, or None when its folder is gone."""
        ...

    def good(self) -> str | None:
        """The SHA of the last tree whose runner completed one loop and read `main` (AD-1)."""
        ...

    def mark_good(self, sha: str) -> None:
        """Record this tree as the last good one, and forget its counted starts."""
        ...

    def clear_starts(self, sha: str) -> None:
        """Forget the counted starts of this tree: its runner completed a loop or ended on purpose."""
        ...

    def returned(self) -> str | None:
        """The SHA of the tree the Factory gave up on, or None while no return is open."""
        ...

    def give_up(self, sha: str) -> None:
        """Record that this tree did not run, as the launcher does after its last start."""
        ...

    def clear_returned(self) -> None: ...

    def digest(self, sha: str) -> str | None:
        """The content digest of the deployed tree on disk, or None when its folder is missing."""
        ...
