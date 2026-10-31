import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime

from celestia.modules.control.models.presenters.factory_status_presenter import FactoryStatusPresenter
from celestia.modules.control.models.requests.pause_factory_request import PauseFactoryRequest
from celestia.modules.control.usecases.control_file import read_control, write_control
from celestia.modules.control.usecases.notices import send_notice
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.power_api import PowerApi
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.utils.factory_error import FactoryError

NOTICE = "The Factory is pausing: finish your current step, then wait."
HEADLINE = "Paused. Every Agent finishes its current step, then waits."

logger = logging.getLogger(__name__)


class PauseFactoryUseCase:
    """`control.pause`: record the pause, release `caffeinate`, and tell every Agent (AD-1, AD-12).

    Running work finishes its step; no new Story starts, because the claim path reads this state
    (`CF410`, Story 4.2).
    """

    def __init__(
        self,
        power: PowerApi,
        snapshots: SnapshotRepository,
        registry: RegistryRepository,
        records: RecordRepository,
        bus: CommandBus,
        health: HealthProblemRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._power = power
        self._snapshots = snapshots
        self._registry = registry
        self._records = records
        self._bus = bus
        self._health = health
        self._now = now

    def execute(self, request: PauseFactoryRequest) -> FactoryStatusPresenter:
        now = self._now()
        state = replace(read_control(self._snapshots), paused=True, paused_at=now)
        write_control(self._snapshots, state, now)
        self._release_awake()
        request_id = f"runner:notice:pause:{now.strftime('%Y-%m-%dT%H:%M')}"
        for session in self._registry.sessions():
            send_notice(self._records, self._bus, session.agent_id, request_id, NOTICE, now)
        return FactoryStatusPresenter.of("paused", HEADLINE, self._health.problems())

    def _release_awake(self) -> None:
        """A failed release never stops the pause; the `control` loop releases it again."""
        try:
            self._power.release_awake()
        except FactoryError as error:
            logger.warning("the Mac was not released from `caffeinate`: %s", error.message)
