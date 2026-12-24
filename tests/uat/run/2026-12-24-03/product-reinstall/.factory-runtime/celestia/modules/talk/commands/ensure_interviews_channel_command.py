from dataclasses import dataclass

from celestia.shared.common.models.seedwork.command import Command


@dataclass(frozen=True)
class EnsureInterviewsChannelCommand(Command):
    """`control.start` creates the public `interviews` Channel when it is absent (FR-24)."""
