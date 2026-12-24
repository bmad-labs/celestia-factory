from dataclasses import dataclass

from celestia.shared.common.models.seedwork.command import Command


@dataclass(frozen=True)
class SyncStagingCommand(Command):
    """Merge `main` into `staging` (AD-7). Raises `FactoryError` `CF609` on a conflict."""
