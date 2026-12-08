from dataclasses import dataclass

from celestia.shared.common.models.seedwork.command import Command


@dataclass(frozen=True)
class ResumeFactoryCommand(Command):
    """Carry on: clear the pause and tell every Agent (AD-1, AD-13)."""
