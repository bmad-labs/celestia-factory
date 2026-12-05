import logging
from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.sessions.models.requests.restart_sessions_request import RestartSessionsRequest
from celestia.modules.sessions.models.responses.tick_response import TickResponse
from celestia.modules.sessions.usecases.notices import send_notice
from celestia.modules.sessions.usecases.relaunch import RelaunchSession
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.process_api import ProcessApi
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.entities.shutdown import (
    Relaunch,
    SessionShutdown,
    Shutdown,
    ShutdownMode,
    ShutdownPhase,
)
from celestia.shared.domain.enums.role import SHARED_ROLES
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.runtime_repository import RuntimeRepository
from celestia.shared.domain.repositories.stop_repository import StopRepository
from celestia.shared.domain.rules.inbox import notice
from celestia.shared.domain.rules.restart_limits import restart_reason
from celestia.shared.domain.rules.shutdown_notice import shutdown_notice
from celestia.shared.domain.types.session_verdict import EndReason
from celestia.utils.factory_error import FactoryError

RESTART_PROBLEM = "restart"
# A launch refused while the killed process is still listed succeeds on the next tick; three in a row is
# a session that cannot come back, and the User has to see it.
RELAUNCH_ATTEMPTS = 3

logger = logging.getLogger(__name__)


class RestartOnSignalUseCase:
    """`tick`: restart a session at its idle safe point, through the one shutdown order (AD-1, Story 1.17).

    Two causes: the session runs another runtime SHA than the deployed one (`runtime-update`), or its own
    launch Profile's compaction, RSS or age limit is reached (`signal-restart`). The step goes into the
    `restart` record `AdvanceStopUseCase` advances: notice, final save, SIGTERM, SIGKILL, `session.ended`.
    Once the step is done this entry sends the one launch command again, so the session comes back on the
    deployed runtime with its new Profile, and the step is dropped. A factory stop owns the record while it
    runs, so nothing here touches it then.
    """

    def __init__(
        self,
        registry: RegistryRepository,
        stop: StopRepository,
        runtime: RuntimeRepository,
        process: ProcessApi,
        relaunch: RelaunchSession,
        records: RecordRepository,
        bus: CommandBus,
        health: HealthProblemRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._registry = registry
        self._stop = stop
        self._runtime = runtime
        self._process = process
        self._relaunch = relaunch
        self._records = records
        self._bus = bus
        self._health = health
        self._now = now
        self._attempts: dict[str, int] = {}
        self._deploy_misses = 0

    def execute(self, request: RestartSessionsRequest) -> TickResponse:
        deployed = self._runtime.deployed()
        record = self._stop.read()
        if deployed is None:
            self._clear_stuck(record)
            return TickResponse()
        self._deploy_misses = 0
        if record is not None and record.mode is not ShutdownMode.RESTART:
            # A factory stop, or one Lab session ending, owns the record: no restart joins it.
            return TickResponse()
        saved = record
        record = self._relaunch_done(record)
        record = self._add_due(record, deployed.sha)
        if record is not None and record.sessions:
            if record != saved:
                self._stop.save(record)
            return TickResponse(checked=len(record.sessions))
        if record is not None:
            # A restart record no step is left in is deleted: `control.status` never reads it as a stop.
            self._stop.clear()
        return TickResponse()

    def _clear_stuck(self, record: Shutdown | None) -> None:
        """A record whose steps are all done needs a deploy to relaunch from, and one that does not read
        would hold `registry/stop.json` for ever.

        The read may fail once on a deploy the next tick reads, so the record is kept for
        `RELAUNCH_ATTEMPTS` reads; then the health problem says so and the record is dropped.
        """
        if record is None or record.mode is not ShutdownMode.RESTART:
            return
        if any(step.phase is not ShutdownPhase.DONE for step in record.sessions):
            return
        self._deploy_misses += 1
        if self._deploy_misses < RELAUNCH_ATTEMPTS:
            logger.warning(
                "the runtime deploy did not read; the %s restart waits for the next tick (%d of %d)",
                record.mode,
                self._deploy_misses,
                RELAUNCH_ATTEMPTS,
            )
            return
        if record.sessions:
            message = (
                "the runtime deploy did not read; the sessions a restart ended stay ended. "
                "Run `celestia start` to launch them again."
            )
            self._write(lambda: self._health.add(RESTART_PROBLEM, message, self._now()))
        self._stop.clear()

    def _add_due(self, record: Shutdown | None, deployed_sha: str) -> Shutdown | None:
        """One step per idle session whose cause is due; a session already in a step waits for it."""
        now = self._now()
        for entry in self._sessions():
            if record is not None and record.session(entry.agent_id) is not None:
                continue
            if entry.status is not SessionStatus.IDLE:
                continue
            try:
                reason = restart_reason(entry, deployed_sha, self._rss_mb(entry), now)
            except (FactoryError, OSError) as error:
                logger.warning("%s: the restart check waits for the next tick: %r", entry.agent_id, error)
                continue
            if reason is None:
                continue
            record = self._with_step(record, entry, reason, deployed_sha, now)
        return record

    def _with_step(
        self, record: Shutdown | None, entry: Session, reason: EndReason, deployed_sha: str, now: datetime
    ) -> Shutdown:
        step = SessionShutdown(
            agent_id=entry.agent_id,
            phase=ShutdownPhase.NOTICE,
            noticed_at=now,
            end_reason=reason,
            relaunch=Relaunch(entry.role, entry.session_id, entry.holdout_read),
        )
        record = (
            record.with_session(step)
            if record is not None
            else Shutdown(stopping=True, started_at=now, sessions=(step,), mode=ShutdownMode.RESTART)
        )
        # The session id keeps one restart's notices apart from an earlier restart of another session.
        self._notify(entry, f"runner:notice:restart:{entry.session_id}", deployed_sha, reason, now)
        logger.info("%s: restarts at its next safe point (%s)", entry.agent_id, reason)
        return record

    def _relaunch_done(self, record: Shutdown | None) -> Shutdown | None:
        """Start every session whose step is done again, and drop that step."""
        if record is None or record.mode is not ShutdownMode.RESTART:
            return record
        for step in record.sessions:
            if step.phase is not ShutdownPhase.DONE:
                continue
            if step.relaunch is None:
                # A step that joined from a Lab destroy: it is done, and there is nothing to relaunch.
                record = record.without_session(step.agent_id)
                continue
            try:
                self._relaunch.execute(step.agent_id, step.relaunch)
            except (FactoryError, OSError) as error:
                record = self._relaunch_failed(record, step.agent_id, error)
                continue
            self._attempts.pop(step.agent_id, None)
            self._write(lambda: self._health.remove(RESTART_PROBLEM))
            record = record.without_session(step.agent_id)
        return record

    def _relaunch_failed(self, record: Shutdown, agent_id: str, error: Exception) -> Shutdown:
        attempts = self._attempts.get(agent_id, 0) + 1
        self._attempts[agent_id] = attempts
        logger.warning("%s: the relaunch waits for the next tick: %s", agent_id, error)
        if attempts < RELAUNCH_ATTEMPTS:
            return record
        message = f"{agent_id} did not restart after {attempts} launches: {error}. It has no session now."
        self._write(lambda: self._health.add(RESTART_PROBLEM, message, self._now()))
        # A session the User starts again gets its own three attempts.
        self._attempts.pop(agent_id, None)
        return record.without_session(agent_id)

    def _sessions(self) -> list[Session]:
        try:
            return [entry for entry in self._registry.sessions() if entry.role in SHARED_ROLES]
        except (FactoryError, OSError) as error:
            logger.warning("the registry did not read, no session restarts: %s", error)
            return []

    def _rss_mb(self, entry: Session) -> int | None:
        """The RSS check runs only for a session that still has a Profile with a memory limit."""
        if entry.profile is None or entry.profile.max_rss_mb <= 0:
            return None
        return self._process.rss_mb(entry.pid)

    def _notify(
        self, entry: Session, request_id: str, deployed_sha: str, reason: EndReason, now: datetime
    ) -> None:
        """One item says what happens and rings the Agent, so it saves before the signal (AD-1, D10)."""
        send_notice(
            self._records,
            self._bus,
            entry,
            notice(
                entry.agent_id,
                request_id,
                f"runtime/{deployed_sha}",
                shutdown_notice(reason),
                now,
                session_id=entry.session_id,
            ),
            "restart",
        )

    def _write(self, write: Callable[[], None]) -> None:
        try:
            write()
        except OSError as error:
            logger.warning("could not update the health problem list: %r", error)
