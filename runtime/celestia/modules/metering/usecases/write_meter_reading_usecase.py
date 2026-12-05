import logging
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from typing import Any

from celestia.modules.metering.models.presenters.status_line_presenter import StatusLinePresenter
from celestia.modules.metering.models.requests.write_meter_reading_request import (
    WriteMeterReadingRequest,
)
from celestia.modules.metering.usecases.cost_inputs import (
    SessionStart,
    newest_starts,
    session_starts,
)
from celestia.shared.domain.apis.transcript_api import TranscriptApi
from celestia.shared.domain.entities.meter import MeterReading
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.repositories.meter_repository import MeterRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules import status_line
from celestia.shared.domain.rules.role_title import role_title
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
        records: RecordRepository,
        transcript: TranscriptApi,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._meters = meters
        self._registry = registry
        self._records = records
        self._transcript = transcript
        self._now = now

    def execute(self, request: WriteMeterReadingRequest) -> StatusLinePresenter:
        document = status_line.parse(request.text)
        if document is None:
            return StatusLinePresenter.blank()
        reading = status_line.reading_of(document, self._now())
        if reading is None:
            return StatusLinePresenter.blank()
        self._write(reading)
        return self._line(reading, document)

    def _line(self, reading: MeterReading, document: Mapping[str, Any]) -> StatusLinePresenter:
        """The six-field line: the registry names the session, its start record the Profile (D19)."""
        registered = self._registered(reading.session_id)
        start = self._starts().get(reading.session_id)
        role = registered.role if registered is not None else start.role if start is not None else None
        return StatusLinePresenter.of(
            self._display_name(reading, registered, start),
            role_title(role),
            reading.model or (start.model if start is not None else None),
            status_line.effort_of(document) or (start.effort if start is not None else None),
            self._running_subagents(start),
            reading.cost_usd,
            reading.context_used_pct,
            reading.five_hour.used_pct if reading.five_hour is not None else None,
        )

    def _registered(self, session_id: str) -> Session | None:
        return next(
            (session for session in self._registry.sessions() if session.session_id == session_id), None
        )

    def _starts(self) -> dict[str, SessionStart]:
        """One start per session id, the newest record: the Profile the session runs with (AD-1)."""
        return {start.session_id: start for start in newest_starts(session_starts(self._records))}

    def _running_subagents(self, start: SessionStart | None) -> int:
        """The subagents the session runs now; a transcript it cannot read counts none."""
        transcript = start.transcript if start is not None else None
        if transcript is None:
            return 0
        try:
            return self._transcript.running_subagents(transcript)
        except (FactoryError, OSError) as error:
            logger.warning("%s: the running subagents did not read: %r", transcript, error)
            return 0

    def _write(self, reading: MeterReading) -> None:
        try:
            self._meters.save(reading)
        except (FactoryError, OSError) as error:
            logger.warning("meter reading %s was not written: %r", reading.session_id, error)

    def _display_name(
        self, reading: MeterReading, registered: Session | None, start: SessionStart | None
    ) -> str:
        """The registry's display name, else the start record's, else part of the session id."""
        if registered is not None:
            return registered.display_name
        if start is not None:
            return start.display_name
        return reading.session_id[:UNKNOWN_NAME_LENGTH]
