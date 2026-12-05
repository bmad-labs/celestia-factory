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

    def digest(self, sha: str) -> str | None:
        """The content digest of the deployed tree on disk, or None when its folder is missing."""
        ...
