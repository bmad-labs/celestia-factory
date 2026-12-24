from pathlib import Path
from typing import Protocol


class RuntimeShimsRepository(Protocol):
    """The four commmands of one runtime: `celestia`, `celestia-hook`, `celestia-statusline`, `celestia-guard`."""

    def install(self, runtime_root: Path) -> None:
        """Point every shim at the apps of `runtime_root`; each start and each deploy writes them."""
        ...
