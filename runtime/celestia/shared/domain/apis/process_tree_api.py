from typing import Protocol


class ProcessTreeApi(Protocol):
    def ancestors(self, pid: int) -> list[int]:
        """`pid`, then its parent, and so on up to pid 1; empty when `pid` is not running."""
        ...
