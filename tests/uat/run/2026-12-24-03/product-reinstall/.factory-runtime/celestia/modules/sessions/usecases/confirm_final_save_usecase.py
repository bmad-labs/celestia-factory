import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime

from celestia.modules.sessions.models.presenters.final_save_presenter import FinalSavePresenter
from celestia.modules.sessions.models.requests.confirm_final_save_request import (
    ConfirmFinalSaveRequest,
)
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.shutdown import ShutdownPhase
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.stop_repository import StopRepository
from celestia.shared.domain.rules.epic_restart import (
    EPIC_RESTART,
    epic_handover_written,
)
from celestia.shared.domain.rules.record_files import agent_dir, record_source
from celestia.shared.domain.rules.session_end import session_end_fields, session_end_request_id
from celestia.utils.factory_error import FactoryError

HANDOVER = "handover"
RUNNER = "runner"
STORY_END = "story-end"

logger = logging.getLogger(__name__)


class ConfirmFinalSaveUseCase:
    """`agent.final-save` (`celestia final-save`): mark the caller's stop step done, so SIGTERM comes at once.

    A call outside a stop is acknowledged too: an Agent may report its final save at another session end
    (an Epic restart). A Dev Agent's save outside a stop is that session's end: the AD-6 override stops at
    `in-review` or `blocked`, so the Agent saves its work and the session ends `story-end` with no window
    tick to observe it. The record keeps the tick's own request id, so the later `window-closed` tick
    answers the first record and resumes nothing (AD-1).

    An Epic restart asks for the Handover Note before the save (FR-35), and the stop order reads the save
    only. This is where the order is observed: a save on an `epic-restart` step with no `epic` note since
    its notice logs a missed handover, and the stop goes on.
    """

    def __init__(
        self,
        stop: StopRepository,
        records: RecordRepository,
        registry: RegistryRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._stop = stop
        self._records = records
        self._registry = registry
        self._now = now

    def execute(self, request: ConfirmFinalSaveRequest) -> FinalSavePresenter:
        shutdown = self._stop.read()
        if shutdown is not None and shutdown.stopping:
            step = shutdown.session(request.agent_id)
            if step is not None and step.phase is ShutdownPhase.NOTICE and step.final_save_at is None:
                self._stop.save(shutdown.with_session(replace(step, final_save_at=self._now())))
                logger.info("%s: the final save is written", request.agent_id)
                if step.end_reason == EPIC_RESTART:
                    self._check_handover(request.agent_id, step.noticed_at)
            return FinalSavePresenter()
        self._end_dev_session(request.agent_id, request.session_id)
        return FinalSavePresenter()

    def _end_dev_session(self, agent_id: str, session_id: str | None) -> None:
        """Record a Dev Agent's save as its `story-end`; any other Role and any bad read writes nothing.

        The registered session id names the launch, so a stale save never ends a later one with the same
        agent id. A stop that started after the caller's first check wins: its own writer keeps the reason
        (T10).
        """
        try:
            entry = next(
                (
                    session
                    for session in self._registry.sessions()
                    if session.agent_id == agent_id
                    and (session_id is None or session.session_id == session_id)
                ),
                None,
            )
            if entry is None or entry.role is not Role.DEV:
                return
            shutdown = self._stop.read()
            if shutdown is not None and shutdown.stopping:
                return
            path = f"{agent_dir(entry.agent_id)}/sessions.jsonl"
            request_id = session_end_request_id(entry)
            if self._records.find_by_request_id(path, request_id) is not None:
                return
            fields = session_end_fields(entry, STORY_END, final_save=True)
            self._records.append(
                path, Record.create(RUNNER, "session.ended", request_id, fields, self._now())
            )
        except (FactoryError, OSError) as error:
            logger.warning("%s: the final save is not recorded: %r", agent_id, error)

    def _check_handover(self, agent_id: str, noticed_at: datetime) -> None:
        """Log a missed Epic Handover Note; a log that cannot be read is a warning, never a refusal."""
        path = record_source(HANDOVER, agent_id=agent_id)
        try:
            written = path is not None and epic_handover_written(self._records.records(path), noticed_at)
        except (FactoryError, OSError) as error:
            logger.warning(
                "%s: the handover log did not read, so its note is not checked: %s", agent_id, error
            )
            return
        if not written:
            logger.warning(
                "%s: the final save arrived with no Epic Handover Note since the restart notice; the next "
                "session starts without one",
                agent_id,
            )
