from dataclasses import dataclass

from celestia.shared.common.models.seedwork.command import Command


@dataclass(frozen=True)
class SummarizeStoryCostCommand(Command):
    """Write the merged Story's `cost.summary` once (AD-13)."""

    story_id: str
