from dataclasses import dataclass

from celestia.shared.common.models.seedwork.command import Command


@dataclass(frozen=True)
class EnsureGeneralChannelCommand(Command):
    """`control.start` creates the public `general` Channel when it is absent (Story 2.8)."""
