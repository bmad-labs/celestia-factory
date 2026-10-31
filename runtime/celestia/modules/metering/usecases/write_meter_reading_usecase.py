import logging
from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.metering.models.presenters.status_line_presenter import StatusLinePresenter
from celestia.modules.metering.models.requests.write_meter_reading_request import (
    WriteMeterReadingRequest,
)
from celestia.shared.domain.entities.meter import MeterReading
from celestia.shared.domain.repositories.meter_repository import MeterRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules import status_line
from celestia.utils.factory_error import FactoryError

# Names a session that the registry does not know, for the few characters its id shows instead.
UNKNOWN_NAME_LENGTH = 8

logger = logging.getLogger(__name__)


class WriteMeterReadingUseCase:
    """The status-line entry: write `meter/<session_id>.json` atomically, then print the visible line.

    It never raises for what Claude Code sends: text that is not a status-line object prints `—` and
    writes nothing, and a failed write still prints the line, because a status line that dies breaks
    the User's view while a stale `written_at` only makes the guards ignore that session (AD-13).
    """

    def __init__(
        self,
        meters: MeterRepository,
        registry: RegistryRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._meters = meters
        self._registry = registry
        self._now = now

    def execute(self, request: WriteMeterReadingRequest) -> StatusLinePresenter:
        document = status_line.parse(request.text)
        if document is None:
            return StatusLinePresenter.blank()
        reading = status_line.reading_of(document, self._now())
        if reading is None:
            return StatusLinePresenter.blank()
        self._write(reading)
        return StatusLinePresenter.of(
            self._display_name(reading),
            reading.cost_usd,
            reading.context_used_pct,
            reading.five_hour.used_pct if reading.five_hour is not None else None,
        )

    def _write(self, reading: MeterReading) -> None:
        try:
            self._meters.save(reading)
        except (FactoryError, OSError) as error:
            logger.warning("meter reading %s was not written: %r", reading.session_id, error)

    def _display_name(self, reading: MeterReading) -> str:
        """The registry's display name; a session the runner does not know shows part of its id."""
        for session in self._registry.sessions():
            if session.session_id == reading.session_id:
                return session.display_name
        return reading.session_id[:UNKNOWN_NAME_LENGTH]
