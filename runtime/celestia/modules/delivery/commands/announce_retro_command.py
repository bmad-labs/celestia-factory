from dataclasses import dataclass

from celestia.shared.common.models.seedwork.command import Command
from celestia.utils.factory_error import FactoryError

# The two request edges log these: a refused or unreadable notice never fails the move that asked for it.
# A `ValueError` or a `LookupError` is a bug in the command path and must surface there. The staging sync
# logs every error, because its push already landed and it still owes other states and notices.
RETRO_EDGE_FAILURES = (FactoryError, OSError)


@dataclass(frozen=True)
class AnnounceRetroCommand(Command):
    """Ring the Delivery Manager when a Story ends its work unit: the retrospective is due (FR-31)."""

    story_id: str
    ending: str
