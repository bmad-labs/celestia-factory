from dataclasses import dataclass

from celestia.shared.common.models.seedwork.command import Command


@dataclass(frozen=True)
class RecordRunCostCommand(Command):
    """Take the Story's `cost.reading` after one of its run states moved (AD-13)."""

    story_id: str
    state: str
    request_id: str
