import logging
from datetime import datetime

from celestia.shared.domain.entities.control import DEFAULT_PAUSE_REASON, ControlState
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository

CONTROL = "control.json"

logger = logging.getLogger(__name__)


def read_control(snapshots: SnapshotRepository) -> ControlState:
    """The User's switches; a `control.json` that does not read pauses and holds nothing."""
    try:
        return ControlState.from_document(snapshots.read(CONTROL))
    except (OSError, ValueError) as error:
        logger.warning("%s did not read, the Factory counts as running: %r", CONTROL, error)
        return ControlState()


def write_control(
    snapshots: SnapshotRepository,
    state: ControlState,
    now: datetime,
    pause_reason: str = DEFAULT_PAUSE_REASON,
) -> None:
    """Replace `control.json` whole; `paused_at` and `pause_reason` are written only while paused."""
    snapshots.replace(CONTROL, state.to_document(now, pause_reason))
