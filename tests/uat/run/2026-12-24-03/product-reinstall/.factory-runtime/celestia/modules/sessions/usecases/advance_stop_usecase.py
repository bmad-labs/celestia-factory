import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime, timedelta

from celestia.modules.sessions.models.requests.advance_stop_request import AdvanceStopRequest
from celestia.modules.sessions.models.responses.tick_response import TickResponse
from celestia.shared.domain.apis.process_api import ProcessApi
from celestia.shared.domain.apis.tmux_api import TmuxApi
from celestia.shared.domain.constants.timings import FINAL_SAVE_TIMEOUT, SHUTDOWN_GRACE
from celestia.shared.domain.entities.meter import moment_of
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.entities.shutdown import SessionShutdown, Shutdown, ShutdownMode, ShutdownPhase
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.stop_repository import StopRepository
from celestia.shared.domain.rules.pane_end_line import closes_pane, pane_end_line
from celestia.shared.domain.rules.record_files import agent_dir, lab_of
from celestia.shared.domain.rules.session_end import recorded_end_reason
from celestia.shared.domain.types.session_verdict import EndReason
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

RUNNER = "runner"

logger = logging.getLogger(__name__)


class AdvanceStopUseCase:
    """`tick`: move every session of a running stop one step (AD-1).

    `shutdown` notice → SIGTERM after `celestia final-save` or `FINAL_SAVE_TIMEOUT` 180 s → SIGKILL
    after `SHUTDOWN_GRACE` 10 s → leftover children killed → `session.ended` (`stop`, or the restart
    reason of its step) → the registry entry removed → its pane kept with the end line, or closed for a
    destroyed Lab (RD-5). The step lives in `registry/stop.json`, so a restarted runner continues it and
    every answer of this use case is a small step the one worker thread can take. A `restart` record is the same order for the sessions
    Story 1.17 restarts: its steps stay until `RestartOnSignalUseCase` launched them again. A `session`
    record ends one session, for a Lab destroy, and is deleted once its step is done.
    """

    def __init__(
        self,
        stop: StopRepository,
        registry: RegistryRepository,
        records: RecordRepository,
        process: ProcessApi,
        tmux: TmuxApi,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        final_save_timeout: timedelta = FINAL_SAVE_TIMEOUT,
        grace: timedelta = SHUTDOWN_GRACE,
    ) -> None:
        self._stop = stop
        self._registry = registry
        self._records = records
        self._process = process
        self._tmux = tmux
        self._now = now
        self._final_save_timeout = final_save_timeout
        self._grace = grace

    def execute(self, request: AdvanceStopRequest) -> TickResponse:
        shutdown = self._stop.read()
        if shutdown is None or not shutdown.stopping:
            return TickResponse()
        recorded = shutdown
        entries = {session.agent_id: session for session in self._registry.sessions()}
        now = self._now()
        ended: list[str] = []
        for step in shutdown.sessions:
            if step.phase is ShutdownPhase.DONE:
                continue
            entry = entries.get(step.agent_id)
            if entry is None:
                # Its entry is gone already: nothing is left to signal or record, but a destroyed Lab
                # still closes every pane its records name (RD-5).
                logger.warning("%s: no registry entry left; the stop drops its step", step.agent_id)
                if step.end_reason == "lab-destroyed":
                    self._close_lab_panes(step.agent_id)
                shutdown = shutdown.with_session(replace(step, phase=ShutdownPhase.DONE))
                continue
            try:
                shutdown = self._advance(shutdown, step, entry, now)
            except (FactoryError, OSError) as error:
                logger.warning("%s: the stop waits for the next tick: %r", step.agent_id, error)
                continue
            if shutdown.session(step.agent_id).phase is ShutdownPhase.DONE:
                ended.append(step.agent_id)
        shutdown = self._finish_when_done(shutdown, now)
        checked = len(shutdown.sessions) if shutdown is not None else len(recorded.sessions)
        if shutdown is None:
            # A `session` record is deleted once done, so `control.status` reads no stop from it.
            return TickResponse(checked=checked, ended=tuple(ended))
        # A step that only sent its SIGTERM must be saved too, or the next tick sends it again.
        if shutdown != recorded:
            self._stop.save(shutdown)
        return TickResponse(checked=checked, ended=tuple(ended))

    def _advance(
        self,
        shutdown: Shutdown,
        step,
        entry: Session,
        now: datetime,
    ) -> Shutdown:
        if step.phase is ShutdownPhase.NOTICE:
            if step.final_save_at is None and now - step.noticed_at < self._final_save_timeout:
                return shutdown
            if step.final_save_at is None:
                logger.warning(
                    "%s: no final save within %d s before %s; the session is stopped and its save is "
                    "logged as missed",
                    entry.agent_id,
                    int(self._final_save_timeout.total_seconds()),
                    step.end_reason,
                )
            self._process.terminate(entry.pid)
            return shutdown.with_session(replace(step, phase=ShutdownPhase.TERM, term_at=now))
        if now - (step.term_at or now) < self._grace:
            return shutdown
        return self._end(shutdown, step, entry, now)

    def _end(self, shutdown: Shutdown, step, entry: Session, now: datetime) -> Shutdown:
        """Kill the session, record its end, drop its registry entry, close its window (AD-1, tmux.md).

        `session.ended` goes before the registry entry: an append that fails retries on the next tick,
        while a step whose entry is already gone would lose the record for good. The window goes last,
        so its failure can never cost the record.
        """
        children = self._process.children(entry.pid)
        logger.info("%s: pid %d ends; its children are %s", entry.agent_id, entry.pid, children or "none")
        self._process.kill(entry.pid)
        for child in children:
            self._process.kill(child)
        record = self._record_end(entry, step, now)
        # The pane work precedes the removal: a retried tick still finds the entry and its pid, and
        # `_close_lab_panes` can match an untagged pane against it.
        self._end_pane(entry, step.end_reason, record)
        self._registry.remove(entry.agent_id)
        return shutdown.with_session(replace(step, phase=ShutdownPhase.DONE))

    def _end_pane(self, entry: Session, step_reason: EndReason, record: Record) -> None:
        """A destroyed Lab closes every pane of its Agents, a finished session its own; others stay (RD-5).

        The step's reason decides, because an earlier `crash` record for the same launch must not turn a
        destroy into a kept pane. The line names the record's own reason and time, so a retried tick
        writes what the first one recorded.
        """
        try:
            if step_reason == "lab-destroyed":
                self._close_lab_panes(entry.agent_id)
                return
            end_reason = recorded_end_reason(record)
            if closes_pane(end_reason):
                self._tmux.close_session_pane(entry.window_id, entry.session_id, entry.pid)
                return
            line = pane_end_line(end_reason, moment_of(record.time) or self._now())
            if not self._tmux.print_pane_end(entry.window_id, entry.session_id, line, entry.pid):
                logger.debug("%s: window %s was already gone", entry.agent_id, entry.window_id)
        except (FactoryError, OSError) as error:
            logger.warning("%s: window %s was not kept or closed: %r", entry.agent_id, entry.window_id, error)

    def _close_lab_panes(self, agent_id: str) -> None:
        """Close every pane whose option (or, untagged, pid) names one of the Lab's Agents."""
        lab = lab_of(agent_id)
        if lab is None:
            return
        session_ids = self._lab_session_ids(lab)
        pids = self._lab_pids(lab)
        try:
            panes = self._tmux.panes_with_sessions()
        except (FactoryError, OSError) as error:
            logger.warning("%s: the Lab panes did not list: %r", lab, error)
            return
        for pane_id, tagged, pane_pid in panes:
            # The option names the session; a pane an older runtime left untagged is its recorded pid.
            if tagged not in session_ids and pane_pid not in pids:
                continue
            try:
                self._tmux.kill_window(pane_id)
            except (FactoryError, OSError) as error:
                logger.warning("%s: pane %s was not closed: %r", lab, pane_id, error)

    def _lab_session_ids(self, lab: str) -> set[str]:
        """Every session id the Lab's two Agents recorded, ended or not; an unreadable log is skipped."""
        found: set[str] = set()
        for agent_id in (f"{lab}-dev", f"{lab}-validator"):
            try:
                records = self._records.records(f"{agent_dir(agent_id)}/sessions.jsonl")
            except (FactoryError, OSError) as error:
                logger.warning("%s: its session log did not read: %r", agent_id, error)
                continue
            for record in records:
                session_id = record.fields.get("session_id")
                if record.kind == "session.started" and isinstance(session_id, str):
                    found.add(session_id)
        return found

    def _lab_pids(self, lab: str) -> set[int]:
        """The pids of the Lab's registered Agents, for a pane an older runtime launched untagged."""
        try:
            return {session.pid for session in self._registry.sessions() if lab_of(session.agent_id) == lab}
        except (FactoryError, OSError) as error:
            logger.warning("%s: the registry did not read, no pane matches by pid: %r", lab, error)
            return set()

    def _record_end(self, entry: Session, step: SessionShutdown, now: datetime) -> Record:
        """Append `session.ended` once per launch; an earlier tick's record of it stands.

        Its marker in the request id makes a repeat idempotent, so a step whose end was recorded by a
        tick that then failed still reaches DONE and the stop can finish.
        """
        fields = {
            "agent_id": entry.agent_id,
            "session_id": entry.session_id,
            "end_reason": step.end_reason,
            "compactions": entry.compactions,
            "final_save": step.final_save,
        }
        request_id = f"runner:session:{entry.session_id}:end:{entry.marker}"
        path = f"{agent_dir(entry.agent_id)}/sessions.jsonl"
        existing = self._records.find_by_request_id(path, request_id)
        if existing is not None:
            return existing
        try:
            return self._records.append(path, Record.create(RUNNER, "session.ended", request_id, fields, now))
        except FactoryError as error:
            if error.error_code is not ErrorCode.REQUEST_ID_REUSED:
                raise
            first = self._records.find_by_request_id(path, request_id)
            if first is None:
                raise
            return first

    def _finish_when_done(self, shutdown: Shutdown, now: datetime) -> Shutdown | None:
        """A stop whose sessions all ended is finished: `control.status` answers `stopped` from here.

        A `restart` record is not finished here: its steps stay until `RestartOnSignalUseCase` launched
        every session again, which then deletes the record. A `session` record is deleted here, once,
        because it stops nothing else.
        """
        if any(step.phase is not ShutdownPhase.DONE for step in shutdown.sessions):
            return shutdown
        if shutdown.mode is ShutdownMode.RESTART:
            return shutdown
        if shutdown.mode is ShutdownMode.SESSION:
            self._stop.clear()
            return None
        logger.info("every session ended; the Factory is stopped")
        # The base log window would outlive the stop and leave a server behind.
        try:
            self._tmux.end_session()
        except (FactoryError, OSError) as error:
            logger.warning("the tmux session was not closed: %r", error)
        return replace(shutdown, stopping=False, finished_at=now)
