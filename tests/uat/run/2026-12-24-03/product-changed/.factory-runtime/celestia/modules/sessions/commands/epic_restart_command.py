from dataclasses import dataclass

from celestia.shared.common.models.seedwork.command import Command


@dataclass(frozen=True)
class EpicRestartCommand(Command):
    """Restart the Delivery Manager and the Review Lead for the next Epic (FR-35, AD-1).

    `delivery` sends it once the ending work unit's Retro PR merged. The handler assembles one `restart`
    record, so both sessions end through the one shutdown order and come back with no transcript.
    """

    work_unit: str
