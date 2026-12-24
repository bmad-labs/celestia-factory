from typing import Protocol


class CliShimRepository(Protocol):
    def install(self) -> None:
        """Write `~/.celestia/<repo>/bin/celestia`, the `celestia` command on every Agent's `PATH`."""
        ...
