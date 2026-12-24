from typing import Protocol


class WriteJournal(Protocol):
    """Paths, relative to `.factory/`, that the runner wrote since the last `factory/state` commit (AD-5).

    It survives a runner restart, so the runner's own uncommitted writes are never taken for strays.
    One process owns it: the runner, the only writer of `.factory/` (D20). It takes no lock.
    """

    def note(self, path: str) -> None:
        """Record a path before writing it."""
        ...

    def paths(self) -> frozenset[str]: ...

    def clear(self) -> None:
        """Forget every path, after a commit holds them."""
        ...
