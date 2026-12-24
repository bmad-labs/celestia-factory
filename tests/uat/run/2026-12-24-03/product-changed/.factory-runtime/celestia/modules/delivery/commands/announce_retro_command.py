from dataclasses import dataclass

from celestia.shared.common.models.seedwork.command import Command
from celestia.utils.factory_error import FactoryError

# Both edges log these: a refused or unreadable notice never fails the move that asked for it. A
# `ValueError` or a `LookupError` is a bug in the command path and must surface.
RETRO_EDGE_FAILURES = (FactoryError, OSError)


@dataclass(frozen=True)
class AnnounceRetroCommand(Command):
    """Ring the Delivery Manager when a Story ends its work unit: the retrospective is due (FR-31)."""

    story_id: str
    ending: str
