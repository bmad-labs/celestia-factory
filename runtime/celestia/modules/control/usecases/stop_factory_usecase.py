import logging
from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.control.models.presenters.factory_status_presenter import FactoryStatusPresenter
from celestia.modules.control.models.requests.stop_factory_request import StopFactoryRequest
from celestia.modules.control.usecases.notices import send_notice
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.shutdown import SessionShutdown, Shutdown, ShutdownPhase
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.stop_repository import StopRepository
from celestia.shared.domain.rules.shutdown_notice import shutdown_notice

NOTICE = shutdown_notice("stop")
HEADLINE = "Stopping. Each Agent saves its work first."

logger = logging.getLogger(__name__)


class StopFactoryUseCase:
    """`control.stop`: record the stop and send the `shutdown` notice to every session (AD-1).

    It answers at once: the runner's one worker thread drives the rest from the `tick`, so a session's
    `celestia final-save` and `control.status` are served while the stop waits (AD-1, D16).
    """

    def __init__(
        self,
        stop: StopRepository,
        registry: RegistryRepository,
        records: RecordRepository,
        bus: CommandBus,
        health: HealthProblemRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._stop = stop
        self._registry = registry
        self._records = records
        self._bus = bus
        self._health = health
        self._now = now

    def execute(self, request: StopFactoryRequest) -> FactoryStatusPresenter:
        now = self._now()
        sessions = self._registry.sessions()
        self._stop.save(
            Shutdown(
                # Nothing waits when no session runs: `control.status` answers `stopped` at once.
                stopping=bool(sessions),
                started_at=now,
                sessions=tuple(
                    SessionShutdown(agent_id=session.agent_id, phase=ShutdownPhase.NOTICE, noticed_at=now)
                    for session in sessions
                ),
                finished_at=None if sessions else now,
            )
        )
        for session in sessions:
            # The session id keeps one stop's notices apart from an earlier stop of another session.
            send_notice(
                self._records,
                self._bus,
                session.agent_id,
                f"runner:notice:stop:{session.session_id}",
                NOTICE,
                now,
            )
        logger.info("stopping %d session(s)", len(sessions))
        return FactoryStatusPresenter.of("running", HEADLINE, self._health.problems())
