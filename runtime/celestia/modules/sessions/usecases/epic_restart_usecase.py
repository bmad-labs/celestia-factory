import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime

from celestia.modules.sessions.usecases.notices import send_notice
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.compaction_state import moment_of
from celestia.shared.domain.entities.epic_restart_ask import EpicRestartAsk
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.entities.shutdown import (
    Relaunch,
    SessionShutdown,
    Shutdown,
    ShutdownMode,
    ShutdownPhase,
)
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.repositories.epic_restart_repository import EpicRestartRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.plan_repository import PlanRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.stop_repository import StopRepository
from celestia.shared.domain.rules.epic_restart import (
    EPIC_RESTART,
    EPIC_RESTART_ROLES,
    epic_restart_key,
    epic_restart_notice,
    epic_session_ended,
    review_in_flight,
    unit_last_story,
    unit_still_running,
)
from celestia.shared.domain.rules.inbox import inbox_log, notice
from celestia.shared.domain.rules.record_files import record_source
from celestia.utils.factory_error import FactoryError

RUN_STATES = "runs/*/state.jsonl"
SESSIONS = "sessions"
REGISTRY_PROBLEM = "epic-restart:registry"
EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
# A held restart is retried on the 60 s loop, so twenty tries is twenty minutes before the User is told
# and the ask is dropped; a vanished unit or a Role that never goes idle would otherwise retry for ever.
ATTEMPT_CAP = 20

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class _Guard:
    """What the plan and the run states say about one unit's ending."""

    unit: WorkUnit
    story_id: str | None
    waiting: str | None


class EpicRestartUseCase:
    """FR-35: end the two shared Roles at an Epic edge through the one shutdown order, and start both fresh.

    One `restart` record holds both steps, so `AdvanceStopUseCase` sends each notice, waits for its save,
    signals and records `session.ended` with `end_reason: epic-restart`, and `RestartOnSignalUseCase` starts
    each session again without a transcript. The new session boots on its Role skill and reads its Handover
    Note first.

    A refusal is not a lost restart: the ask is written to `registry/epic-restart.json` before this returns,
    and the `loop` entry retries it. A work unit that still runs a Story, a Review Lead mid-review, a Role
    that is not idle, a plan that does not read and a stop that owns `registry/stop.json` all wait. The ask
    is dropped only when every Role shows a landed restart: a step of this order, or the `session.ended`
    its launch wrote. Twenty tries is the cap; then a health problem names the blocker and the ask is gone.
    """

    def __init__(
        self,
        stop: StopRepository,
        registry: RegistryRepository,
        records: RecordRepository,
        plan: PlanRepository,
        pending: EpicRestartRepository,
        bus: CommandBus,
        health: HealthProblemRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._stop = stop
        self._registry = registry
        self._records = records
        self._plan = plan
        self._pending = pending
        self._bus = bus
        self._health = health
        self._now = now

    def execute(self, work_unit: str) -> None:
        now = self._now()
        record = self._stop.read()
        if record is not None and (record.mode is not ShutdownMode.RESTART or record.finished_at is not None):
            logger.info("the Epic restart waits: the %s record owns registry/stop.json", record.mode)
            self._hold(work_unit, None, now, f"the {record.mode} record owns registry/stop.json")
            return
        guard = self._guard(work_unit, now)
        if guard is None:
            return
        if guard.waiting is not None:
            logger.info(guard.waiting)
            self._hold(work_unit, guard.story_id, now, guard.waiting)
            return
        sessions = self._sessions()
        if sessions is None:
            self._hold(work_unit, guard.story_id, now, "the session registry did not read")
            return
        due = self._due(record, guard, sessions, now)
        if due:
            # The ask is on disk before the writes, so a crash between a notice and the record is retried.
            self._hold(work_unit, guard.story_id, now, "the restart is being written")
            record = self._land(record, due, guard, now)
        unlanded = self._unlanded(record, guard, sessions)
        if unlanded is not None:
            self._hold(work_unit, guard.story_id, now, f"{unlanded} has not ended")
            return
        self._drop(work_unit)

    def retry(self) -> None:
        """`loop`: ask again for every pending unit, so a refusal the merge never repeats is not lost."""
        asks = self._asks()
        for ask in asks or ():
            self.execute(ask.work_unit)

    def _land(
        self,
        record: Shutdown | None,
        due: Sequence[tuple[Session, SessionShutdown, bool]],
        guard: _Guard,
        now: datetime,
    ) -> Shutdown:
        """Send each new notice first, then save the record, so a crash never kills a session unannounced."""
        for entry, _, first in due:
            if not first:
                continue
            send_notice(
                self._records,
                self._bus,
                entry,
                notice(
                    entry.agent_id,
                    epic_restart_key(guard.unit, guard.story_id, str(entry.role)),
                    guard.unit.path,
                    epic_restart_notice(guard.unit.id),
                    now,
                    session_id=entry.session_id,
                ),
                EPIC_RESTART,
            )
        if record is None:
            record = Shutdown(
                stopping=True,
                started_at=now,
                sessions=tuple(step for _, step, _ in due),
                mode=ShutdownMode.RESTART,
            )
        else:
            for _, step, _ in due:
                record = record.with_session(step)
        self._stop.save(record)
        logger.info(
            "%s: the Epic restart ends %s", guard.unit.id, ", ".join(step.agent_id for _, step, _ in due)
        )
        return record

    def _unlanded(self, record: Shutdown | None, guard: _Guard, sessions: Sequence[Session]) -> str | None:
        """The first Role whose restart has not landed: no Epic step, and no ended launch after the notice.

        A notice and an inbox key only prove that a request was written. A crash between them and the
        record would leave the sessions ended and never started again, so the ask waits for the step or
        for the launch's own `session.ended`.
        """
        return next((entry.agent_id for entry in sessions if not self._landed(entry, record, guard)), None)

    def _landed(self, entry: Session, record: Shutdown | None, guard: _Guard) -> bool:
        """True when this Role's restart landed: its Epic step is in the record, or its launch ended."""
        step = None if record is None else record.session(entry.agent_id)
        if step is not None and step.end_reason == EPIC_RESTART:
            return True
        written = self._notice_record(entry, guard)
        if written is None:
            return False
        # A notice whose time does not read bounds nothing, so an earlier epic end counts: a replay of a
        # finished restart must not end the new sessions again.
        return self._ended(entry, moment_of(written.time) or EPOCH)

    def _notice_record(self, entry: Session, guard: _Guard) -> Record | None:
        return self._records.find_by_request_id(
            inbox_log(entry.agent_id), epic_restart_key(guard.unit, guard.story_id, str(entry.role))
        )

    def _ended(self, entry: Session, noticed_at: datetime) -> bool:
        path = record_source(SESSIONS, agent_id=entry.agent_id)
        if path is None:
            return False
        try:
            return epic_session_ended(self._records.records(path), noticed_at)
        except (FactoryError, OSError) as error:
            logger.warning("%s: the session log did not read: %s", entry.agent_id, error)
            return False

    def _guard(self, work_unit: str, now: datetime) -> _Guard | None:
        """The unit, its last Story and what still holds the restart back; None when a read cannot answer.

        Both reads are here because a read that fails stops the restart rather than passing the guard by
        default: a Delivery Manager that restarts beside a running Story loses that Story's context, and
        the pending ask makes the `loop` entry ask again.
        """
        try:
            units, stories = self._plan.index()
            runs = [
                Run.from_records(self._records.records(path)) for path in self._records.log_paths(RUN_STATES)
            ]
        except (FactoryError, OSError, ValueError) as error:
            logger.warning(
                "%s: the plan or the run states did not read; the Epic restart waits: %s", work_unit, error
            )
            self._hold(work_unit, None, now, "the plan or the run states did not read")
            return None
        unit = next((entry for entry in units if entry.id == work_unit), None)
        if unit is None:
            logger.warning("%s: the plan holds no such work unit; the Epic restart waits", work_unit)
            self._hold(work_unit, None, now, f"the plan holds no work unit {work_unit}")
            return None
        story_id = unit_last_story(work_unit, stories)
        running = unit_still_running(work_unit, stories, runs)
        if running is not None:
            return _Guard(
                unit, story_id, f"{work_unit}: Story {running} has not ended; the Epic restart waits"
            )
        review = review_in_flight(runs)
        if review is not None:
            return _Guard(
                unit,
                story_id,
                f"{work_unit}: the Review Lead still works Story {review}; the Epic restart waits",
            )
        return _Guard(unit, story_id, None)

    def _due(
        self,
        record: Shutdown | None,
        guard: _Guard,
        sessions: Sequence[Session],
        now: datetime,
    ) -> list[tuple[Session, SessionShutdown, bool]]:
        """One step per Role to end now, and whether each still needs its notice.

        The inbox key suppresses a second notice only: a crash between a notice and the record still needs
        every step, or the sessions that were told would never be ended. A Role that is not idle holds
        both. A step another restart wrote is upgraded in place, with its notice and its clock reset, so
        the Agent hears the Epic handover before the signal; a step already under signal (`TERM`) or done
        is left to its record.
        """
        busy = next((entry for entry in sessions if entry.status is not SessionStatus.IDLE), None)
        if busy is not None:
            logger.info("%s is %s; the Epic restart waits for it to go idle", busy.agent_id, busy.status)
            return []
        due: list[tuple[Session, SessionShutdown, bool]] = []
        for entry in sessions:
            keyed = self._notice_record(entry, guard) is not None
            existing = None if record is None else record.session(entry.agent_id)
            if existing is None:
                if self._landed(entry, record, guard):
                    # This ending already ran: no second step, or the new session would be ended again.
                    continue
                due.append((entry, self._step(entry, now), not keyed))
                continue
            if existing.phase is not ShutdownPhase.NOTICE:
                # The signal is out or the step is done; the record owns it from here.
                continue
            upgraded = self._upgrade(existing, entry, now)
            if upgraded != existing:
                due.append((entry, upgraded, not keyed))
        return due

    def _step(self, entry: Session, now: datetime) -> SessionShutdown:
        """FR-35: the new session starts with no transcript, so no stale context survives."""
        return SessionShutdown(
            agent_id=entry.agent_id,
            phase=ShutdownPhase.NOTICE,
            noticed_at=now,
            end_reason=EPIC_RESTART,
            relaunch=Relaunch(entry.role, entry.session_id, entry.holdout_read, fresh=True),
        )

    def _upgrade(self, existing: SessionShutdown, entry: Session, now: datetime) -> SessionShutdown:
        """A signal restart's step, told to come back fresh and to record the Epic restart as its end.

        A step this order already wrote is left alone: resetting its `noticed_at` every tick would push
        the final-save timeout out of reach.
        """
        if existing.end_reason == EPIC_RESTART:
            return existing
        return replace(
            existing,
            noticed_at=now,
            end_reason=EPIC_RESTART,
            relaunch=Relaunch(entry.role, entry.session_id, entry.holdout_read, fresh=True),
        )

    def _sessions(self) -> list[Session] | None:
        try:
            entries = self._registry.sessions()
        except (FactoryError, OSError) as error:
            logger.warning("the registry did not read, the Epic restart waits: %s", error)
            return None
        return [entry for entry in entries if entry.role in EPIC_RESTART_ROLES]

    def _asks(self) -> tuple[EpicRestartAsk, ...] | None:
        """The pending asks; None when the snapshot does not read, and the file is left as it is."""
        try:
            return self._pending.read()
        except (OSError, TypeError, ValueError) as error:
            logger.warning("the pending Epic restarts did not read; the file stays as it is: %s", error)
            self._problem(
                REGISTRY_PROBLEM,
                f"registry/epic-restart.json does not read ({error}); fix or delete it, then replay the "
                "Retro merge",
            )
            return None

    def _hold(self, work_unit: str, story_id: str | None, now: datetime, blocker: str) -> None:
        """Keep the ask the merge made, so the `loop` entry asks again for this unit."""
        asks = self._asks()
        if asks is None:
            return
        earlier = next((ask for ask in asks if ask.work_unit == work_unit), None)
        if earlier is not None and (story_id is None or earlier.story_id in (None, story_id)):
            ask = replace(earlier, story_id=story_id or earlier.story_id, attempts=earlier.attempts + 1)
        else:
            ask = EpicRestartAsk(work_unit, story_id, now)
        rest = [entry for entry in asks if entry.work_unit != work_unit]
        if ask.attempts >= ATTEMPT_CAP:
            self._give_up(work_unit, ask, blocker, rest)
            return
        self._write([*rest, ask])

    def _give_up(
        self, work_unit: str, ask: EpicRestartAsk, blocker: str, rest: Sequence[EpicRestartAsk]
    ) -> None:
        """Stop retrying, name the blocker for the User, and drop the ask so the loop stops asking."""
        self._write(rest)
        message = (
            f"the Epic restart for {work_unit} waited {ask.attempts} times and is dropped: {blocker}. "
            "Fix that, then replay the Retro merge"
        )
        logger.warning(message)
        self._problem(f"epic-restart:{work_unit}", message)

    def _drop(self, work_unit: str) -> None:
        asks = self._asks()
        if asks is None:
            return
        self._write([ask for ask in asks if ask.work_unit != work_unit])
        self._close(f"epic-restart:{work_unit}")

    def _write(self, asks: Sequence[EpicRestartAsk]) -> None:
        try:
            self._pending.save(tuple(asks))
        except OSError as error:
            logger.warning("the pending Epic restart did not write: %s", error)

    def _problem(self, key: str, message: str) -> None:
        self._health_write(lambda: self._health.add(key, message, self._now()))

    def _close(self, key: str) -> None:
        self._health_write(lambda: self._health.remove(key))

    def _health_write(self, write: Callable[[], None]) -> None:
        try:
            write()
        except OSError as error:
            logger.warning("could not update the health problem list: %r", error)
