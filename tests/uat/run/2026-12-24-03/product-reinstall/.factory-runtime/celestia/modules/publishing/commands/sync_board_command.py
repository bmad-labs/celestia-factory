from dataclasses import dataclass

from celestia.shared.common.models.seedwork.command import Command


@dataclass(frozen=True)
class SyncBoardCommand(Command):
    """Write the plan's Epics and Stories on the Progress Board (AD-11, FR-6)."""
