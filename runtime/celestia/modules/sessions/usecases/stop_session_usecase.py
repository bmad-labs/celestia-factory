import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime

from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.session import Session
from celestia.shared.domain.entities.shutdown import SessionShutdown, Shutdown, ShutdownMode, ShutdownPhase
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.stop_repository import StopRepository
from celestia.shared.domain.rules.inbox import inbox_log, notice
from celestia.shared.domain.rules.record_files import lab_of
from celestia.shared.domain.rules.shutdown_notice import SAVE, notice_for
from celestia.shared.domain.types.session_verdict import EndReason
from celestia.utils.factory_error import FactoryError

NOTICE_ITEM = "notice"

logger = logging.getLogger(__name__)


class StopSessionUseCase:
    """`lab-destroy`: end one session through the one shutdown order, without stopping the Factory (AD-1).

    The step goes into a `session` record, which `AdvanceStopUseCase` advances and then deletes. The
    Agent reads a notice first and calls `celestia final-save`, so the signal waits for its save or for
    the final-save timeout. A session with no registry entry is left alone: nothing is recorded.
    """

    def __init__(
        self,
        stop: StopRepository,
        registry: RegistryRepository,
        records: RecordRepository,
        bus: CommandBus,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._stop = stop
        self._registry = registry
        self._records = records
        self._bus = bus
        self._now = now

    def execute(self, agent_id: str, end_reason: EndReason) -> None:
        entry = next((session for session in self._registry.sessions() if session.agent_id == agent_id), None)
        if entry is None:
            logger.info("%s: no session to stop", agent_id)
            return
        now = self._now()
        record = self._stop.read()
        if record is not None and not record.stopping:
            # A finished stop keeps its `stopped` state: no session survives it, so nothing is left to stop.
            logger.info("%s: the Factory is stopped, its record stays", agent_id)
            return
        step = self._join(record.session(agent_id) if record is not None else None, agent_id, end_reason, now)
        # A running stop or restart keeps its record and its mode: this step only joins it.
        shutdown = (
            record.with_session(step)
            if record is not None
            else Shutdown(stopping=True, started_at=now, sessions=(step,), mode=ShutdownMode.SESSION)
        )
        self._stop.save(shutdown)
        self._notify(entry, end_reason, now)

    def _join(
        self,
        existing: SessionShutdown | None,
        agent_id: str,
        end_reason: EndReason,
        now: datetime,
    ) -> SessionShutdown:
        """The step this stop keeps for one Agent.

        A step past its notice is left as it is, so a dying session gets no second notice or second
        180 s window. A done step of a restart loses its relaunch: the destroy wins over the restart.
        """
        if existing is not None and existing.phase is ShutdownPhase.DONE:
            return replace(existing, relaunch=None)
        if existing is not None:
            # The Agent was told already: its notice time, its save and its reason stand.
            return existing
        return SessionShutdown(
            agent_id=agent_id, phase=ShutdownPhase.NOTICE, noticed_at=now, end_reason=end_reason
        )

    def _notify(self, entry: Session, end_reason: EndReason, now: datetime) -> None:
        """One item says why the session ends and rings it, so it saves before the signal (AD-1, D10)."""
        lab = lab_of(entry.agent_id) or entry.agent_id
        line = notice_for(end_reason) or f"{lab} is closing; this session ends ({end_reason})."
        try:
            self._records.append(
                inbox_log(entry.agent_id),
                notice(
                    entry.agent_id,
                    f"runner:notice:{end_reason}:{entry.session_id}",
                    f"lab:{lab}",
                    f"{line} {SAVE}",
                    now,
                ),
            )
            self._bus.execute(WakeAgentCommand(entry.agent_id, NOTICE_ITEM))
        except (FactoryError, OSError) as error:
            # The step still runs: the final-save timeout covers a notice that never arrived.
            logger.warning("%s: the stop notice did not reach the session: %s", entry.agent_id, error)
