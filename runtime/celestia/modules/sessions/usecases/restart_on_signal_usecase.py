import logging
from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.sessions.models.requests.restart_sessions_request import RestartSessionsRequest
from celestia.modules.sessions.models.responses.tick_response import TickResponse
from celestia.modules.sessions.usecases.notices import send_notice
from celestia.modules.sessions.usecases.relaunch import RelaunchSession
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.process_api import ProcessApi
from celestia.shared.domain.apis.session_lock_api import SessionLockApi
from celestia.shared.domain.entities.config import TimeoutSettings
from celestia.shared.domain.entities.control import ControlState
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.entities.shutdown import (
    Relaunch,
    SessionShutdown,
    Shutdown,
    ShutdownMode,
    ShutdownPhase,
)
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.runtime_repository import RuntimeRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.repositories.stop_repository import StopRepository
from celestia.shared.domain.rules.health_digest import DEAF_SESSION_KEY, RESTART_LIMIT_KEY
from celestia.shared.domain.rules.inbox import inbox_log, notice, unacked
from celestia.shared.domain.rules.live_session import is_live
from celestia.shared.domain.rules.restart_limits import (
    SIGNAL_RESTART,
    restart_reason,
    stuck_cause,
    stuck_due,
)
from celestia.shared.domain.rules.shutdown_notice import shutdown_notice
from celestia.shared.domain.types.health_problem import HealthProblem
from celestia.shared.domain.types.session_verdict import EndReason
from celestia.utils.factory_error import FactoryError

RESTART_PROBLEM = "restart"
CONTROL = "control.json"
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
        locks: SessionLockApi,
        relaunch: RelaunchSession,
        records: RecordRepository,
        bus: CommandBus,
        health: HealthProblemRepository,
        snapshots: SnapshotRepository,
        config: ConfigRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._registry = registry
        self._stop = stop
        self._runtime = runtime
        self._process = process
        self._locks = locks
        self._relaunch = relaunch
        self._records = records
        self._bus = bus
        self._health = health
        self._snapshots = snapshots
        self._config = config
        self._now = now
        self._attempts: dict[str, int] = {}
        self._deploy_misses = 0
        # The stuck-session clock, its restarts per Factory start, and the one limit marker (D31).
        self._stuck_since: dict[str, datetime] = {}
        self._stuck_restarts: dict[str, int] = {}
        self._last_restart_at: dict[str, datetime] = {}
        self._limit_written: set[str] = set()
        # When each non-stuck session last read healthy; the restart count resets only after the wait.
        self._healthy_since: dict[str, datetime] = {}
        # The markers name the previous Factory start's counter, which this process does not hold.
        self._markers_cleared = False

    def execute(self, request: RestartSessionsRequest) -> TickResponse:
        self._clear_restart_limits()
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
        """One step per session whose cause is due; a session already in a step waits for it.

        A stuck session — blocked on a pane prompt, or idle with an unproven wake — restarts through the
        same step once its cause lasted `blocked_session_restart_min`, inside the `hold`, the pause, and
        `session_restart_cap` (AD-1, D31). The deploy and Profile causes keep their `IDLE` filter.
        """
        now = self._now()
        settings = self._settings()
        problems = self._health_problems()
        if problems is None:
            # A health read that failed says nothing about a recovery: no key, clock or count changes.
            return record
        deaf_since = {
            problem.key.removeprefix(DEAF_SESSION_KEY): problem.since
            for problem in problems
            if problem.key.startswith(DEAF_SESSION_KEY)
        }
        limit_markers = {
            problem.key.removeprefix(RESTART_LIMIT_KEY)
            for problem in problems
            if problem.key.startswith(RESTART_LIMIT_KEY)
        }
        control = self._control()
        sessions = self._sessions()
        if sessions is None:
            return record
        live_ids = {entry.agent_id for entry in sessions}
        for agent in [name for name in deaf_since if name not in live_ids]:
            # A session that ended kept its key; the next entry with this id must not inherit it.
            self._clear_deaf(agent)
            self._reset_restarts(agent)
            deaf_since.pop(agent)
        for agent in limit_markers - live_ids:
            # A marker whose session ended mid-run would ask the owner for the rest of the health TTL.
            self._clear_limit(agent)
        for entry in sessions:
            if record is not None and record.session(entry.agent_id) is not None:
                continue
            if not self._live(entry):
                # A session that ended itself keeps its last status; it needs no restart and no count.
                self._clear_deaf(entry.agent_id)
                self._reset_restarts(entry.agent_id)
                continue
            if entry.agent_id in deaf_since and not self._waiting_items(entry.agent_id):
                # The Agent acked its work: the wake was answered even though no `WakeAgentCommand` ran.
                self._clear_deaf(entry.agent_id)
                deaf_since.pop(entry.agent_id)
                self._reset_restarts(entry.agent_id)

            cause = stuck_cause(entry, frozenset(deaf_since))
            if cause is not None:
                self._healthy_since.pop(entry.agent_id, None)
                if settings is not None:
                    record = self._stuck_step(
                        record, entry, cause, deployed_sha, deaf_since, settings, control, now
                    )
                continue
            if entry.status is not SessionStatus.IDLE:
                if entry.status is SessionStatus.BUSY:
                    # A busy Agent proved its wake: only this status resets the count without the wait.
                    self._reset_restarts(entry.agent_id)
                self._recover(entry)
                self._settle(entry, now, settings)
                continue
            try:
                reason = restart_reason(entry, deployed_sha, self._rss_mb(entry), now)
            except (FactoryError, OSError) as error:
                logger.warning("%s: the restart check waits for the next tick: %r", entry.agent_id, error)
                continue
            if reason is None:
                self._recover(entry)
                self._settle(entry, now, settings)
                continue
            record = self._with_step(record, entry, reason, deployed_sha, now)
        return record

    def _settle(self, entry: Session, now: datetime, settings: TimeoutSettings | None) -> None:
        """A healthy session resets its restart count only after `blocked_session_restart_min` healthy.

        A tick that merely reads `STARTING` or `IDLE` between two stuck episodes is not a recovery, so
        the cap still binds; a real recovery gives the session its allowance again (Q3, D31). A booting
        session is not healthy yet: its timer starts when it leaves `STARTING`.
        """
        if settings is None:
            return
        if entry.status is SessionStatus.STARTING:
            self._healthy_since.pop(entry.agent_id, None)
            return
        since = self._healthy_since.setdefault(entry.agent_id, now)
        if stuck_due(since, now, settings.blocked_session_restart_min):
            self._reset_restarts(entry.agent_id)

    def _reset_restarts(self, agent_id: str) -> None:
        """The session recovered: its next stuck episode gets the full allowance again."""
        self._stuck_restarts.pop(agent_id, None)
        self._stuck_since.pop(agent_id, None)
        self._healthy_since.pop(agent_id, None)

    def _stuck_step(
        self,
        record: Shutdown | None,
        entry: Session,
        cause: str,
        deployed_sha: str,
        deaf_since: dict[str, datetime],
        settings: TimeoutSettings,
        control: ControlState,
        now: datetime,
    ) -> Shutdown | None:
        """One step for a stuck session once its cause is old enough, or the one limit marker at the cap.

        The deploy and Profile causes outrank the cap: a session on an older tree restarts whatever its
        stuck count says, so the cap counts only restarts the stuck cause itself started.
        """
        agent = entry.agent_id
        onset = self._stuck_since.setdefault(agent, deaf_since.get(agent, now))
        if not stuck_due(onset, now, settings.blocked_session_restart_min):
            return record
        if control.paused or control.is_held(agent):
            logger.debug("%s: stuck (%s) but the Factory holds it; no restart", agent, cause)
            return record
        try:
            reason = restart_reason(entry, deployed_sha, self._rss_mb(entry), now)
        except (FactoryError, OSError) as error:
            logger.warning("%s: the restart check waits for the next tick: %r", agent, error)
            return record
        if reason is None and self._stuck_restarts.get(agent, 0) >= settings.session_restart_cap:
            self._write_limit(entry, cause, settings.session_restart_cap, now)
            return record
        record = self._with_step(record, entry, reason or SIGNAL_RESTART, deployed_sha, now)
        if reason is None:
            self._stuck_restarts[agent] = self._stuck_restarts.get(agent, 0) + 1
            self._last_restart_at[agent] = now
        self._stuck_since[agent] = now
        return record

    def _write_limit(self, entry: Session, cause: str, cap: int, now: datetime) -> None:
        """At the cap one health problem says so; the sweep opens the owner's one question (Task 7)."""
        agent = entry.agent_id
        if agent in self._limit_written:
            return
        last = self._last_restart_at.get(agent)
        at = last.isoformat(timespec="seconds") if last is not None else "none"
        message = (
            f"{agent}: the runner restarted it {cap} times; the last at {at}; "
            f"the restart limit is reached ({cause})"
        )
        try:
            self._health.add(f"{RESTART_LIMIT_KEY}{agent}", message, now)
        except (FactoryError, OSError) as error:
            logger.warning("%s: the restart-limit problem did not write: %r", agent, error)
            return
        self._limit_written.add(agent)

    def _recover(self, entry: Session) -> None:
        """A non-stuck session drops its clock and marker; a booting one keeps its deaf key (D31)."""
        agent = entry.agent_id
        if entry.status is not SessionStatus.STARTING:
            # A restarted session boots as `STARTING`; its clock and deaf key are the same episode.
            self._stuck_since.pop(agent, None)
            self._clear_deaf(agent)
        self._limit_written.discard(agent)
        self._clear_limit(agent)

    def _clear_limit(self, agent_id: str) -> None:
        """The restart limit is not in force for this session: drop its marker and its written flag."""
        self._limit_written.discard(agent_id)
        try:
            self._health.remove(f"{RESTART_LIMIT_KEY}{agent_id}")
        except (FactoryError, OSError) as error:
            logger.warning("%s: the restart-limit problem did not clear: %r", agent_id, error)

    def _clear_deaf(self, agent_id: str) -> None:
        """The session is not deaf: no unacked work, no live process, guarded, or no longer idle."""
        try:
            self._health.remove(f"{DEAF_SESSION_KEY}{agent_id}")
        except (FactoryError, OSError) as error:
            logger.warning("%s: the deaf-session problem did not clear: %r", agent_id, error)

    def _clear_restart_limits(self) -> None:
        """This process holds no restart count, so a marker from the previous Factory start is stale."""
        if self._markers_cleared:
            return
        try:
            problems = self._health.problems()
        except (FactoryError, KeyError, OSError, ValueError) as error:
            logger.warning("registry/health.json did not read; the restart markers stay: %s", error)
            return
        self._markers_cleared = True
        for problem in problems:
            if problem.key.startswith(RESTART_LIMIT_KEY):
                self._write(lambda key=problem.key: self._health.remove(key))

    def _waiting_items(self, agent_id: str) -> bool:
        """True while the Agent still has an unacked item; a read fault keeps the key, not drops it."""
        try:
            return bool(unacked(self._records.records(inbox_log(agent_id))))
        except (FactoryError, KeyError, OSError, ValueError) as error:
            logger.warning("%s: the inbox did not read; the deaf state stays: %s", agent_id, error)
            return True

    def _live(self, entry: Session) -> bool:
        """The registry entry's process still runs; an unreadable answer counts as live."""
        try:
            return is_live(entry, self._locks, self._process)
        except (FactoryError, OSError) as error:
            logger.warning("%s: the liveness check did not read: %r", entry.agent_id, error)
            return True

    def _settings(self) -> TimeoutSettings | None:
        """The waits the stuck path reads; a config that does not read waits for the next tick."""
        try:
            return self._config.load().factory.timeouts
        except (AttributeError, FactoryError, KeyError, OSError, TypeError, ValueError) as error:
            logger.warning("factory.toml did not read; the stuck-session restart waits: %s", error)
            return None

    def _health_problems(self) -> tuple[HealthProblem, ...] | None:
        """The open health problems; None when the read failed, so nothing reads as cleared."""
        try:
            return tuple(self._health.problems())
        except (FactoryError, KeyError, OSError, ValueError) as error:
            logger.warning("registry/health.json did not read; the stuck state waits: %s", error)
            return None

    def _control(self) -> ControlState:
        """The User's switches; a `control.json` that does not read counts the Factory as running."""
        try:
            return ControlState.from_document(self._snapshots.read(CONTROL))
        except (OSError, ValueError) as error:
            logger.warning("%s did not read, the Factory counts as running: %r", CONTROL, error)
            return ControlState()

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
        # The session id and its run keep one restart's notices apart from another restart's.
        self._notify(
            entry,
            f"runner:notice:restart:{entry.session_id}:{entry.started_at:%Y%m%dT%H%M%S}",
            deployed_sha,
            reason,
            now,
        )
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

    def _sessions(self) -> list[Session] | None:
        """Every registry entry, shared and Lab; None when the registry did not read, so no key is dropped."""
        try:
            return list(self._registry.sessions())
        except (FactoryError, OSError) as error:
            logger.warning("the registry did not read, no session restarts: %s", error)
            return None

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
