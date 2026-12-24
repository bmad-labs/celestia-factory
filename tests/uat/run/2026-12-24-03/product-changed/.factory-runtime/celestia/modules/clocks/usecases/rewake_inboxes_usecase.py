import logging
from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.clocks.models.requests.rewake_inboxes_request import RewakeInboxesRequest
from celestia.modules.clocks.models.responses.clock_response import ClockResponse
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.constants.timings import INBOX_REWAKE_AGE
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.inbox import inbox_log, unacked

logger = logging.getLogger(__name__)


class RewakeInboxesUseCase:
    """`tick`: ring every idle Agent whose unacked item is older than one tick (D16).

    A lost doorbell comes again on the next tick, one tick later, never a stuck record. The wake itself
    re-checks the Agent's status, so a busy Agent that the registry still calls idle is left alone.
    """

    def __init__(
        self,
        registry: RegistryRepository,
        records: RecordRepository,
        bus: CommandBus,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._registry = registry
        self._records = records
        self._bus = bus
        self._now = now

    def execute(self, request: RewakeInboxesRequest) -> ClockResponse:
        cutoff = self._now() - INBOX_REWAKE_AGE
        woken = []
        for entry in self._registry.sessions():
            if entry.status is not SessionStatus.IDLE or not self._stale(entry.agent_id, cutoff):
                continue
            try:
                self._bus.execute(WakeAgentCommand(entry.agent_id))
            except Exception as error:  # noqa: BLE001 -- one Agent never stops the tick
                logger.warning("%s: the re-wake failed: %r", entry.agent_id, error)
                continue
            woken.append(entry.agent_id)
        return ClockResponse(tuple(woken))

    def _stale(self, agent_id: str, cutoff: datetime) -> bool:
        """True when one unacked item waited past the tick that should have delivered it."""
        waiting = unacked(self._records.records(inbox_log(agent_id)))
        return any(_moment(record) <= cutoff for record in waiting)


def _moment(record: Record) -> datetime:
    """The record's time in UTC, or the far future for a line whose time is not a date.

    A line with no offset would compare as a naive value; UTC is what every writer stamps.
    """
    try:
        moment = datetime.fromisoformat(record.time)
    except TypeError, ValueError:
        return datetime.max.replace(tzinfo=UTC)
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)
