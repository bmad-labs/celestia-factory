import logging
import os
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime

from celestia.modules.control.models.presenters.factory_status_presenter import FactoryStatusPresenter
from celestia.modules.control.models.requests.resume_factory_request import ResumeFactoryRequest
from celestia.modules.control.usecases.control_file import read_control, write_control
from celestia.modules.control.usecases.notices import send_notice
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.power_api import PowerApi
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.utils.factory_error import FactoryError

NOTICE = "The Factory is running again: carry on from your last recorded state."
HEADLINE = "Running again. Agents carry on from their last recorded state."
STILL_PAUSED = "Paused. Another reason keeps the Factory paused."

logger = logging.getLogger(__name__)


class ResumeFactoryUseCase:
    """`control.resume`: clear the pause, take `caffeinate` again, and tell every Agent (AD-1, AD-12)."""

    def __init__(
        self,
        power: PowerApi,
        snapshots: SnapshotRepository,
        registry: RegistryRepository,
        records: RecordRepository,
        bus: CommandBus,
        health: HealthProblemRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        pid: Callable[[], int] = os.getpid,
    ) -> None:
        self._power = power
        self._snapshots = snapshots
        self._registry = registry
        self._records = records
        self._bus = bus
        self._health = health
        self._now = now
        self._pid = pid

    def execute(
        self, request: ResumeFactoryRequest, release_reason: str | None = None
    ) -> FactoryStatusPresenter:
        now = self._now()
        state = read_control(self._snapshots)
        if release_reason is not None and not state.paused:
            return FactoryStatusPresenter.of("running", HEADLINE, self._health.problems())
        remaining = (
            state.pause_reasons
            if release_reason is None
            else tuple(reason for reason in state.pause_reasons if reason != release_reason)
        )
        if release_reason is not None and remaining:
            write_control(self._snapshots, replace(state, paused=True, pause_reasons=remaining), now)
            return FactoryStatusPresenter.of("paused", STILL_PAUSED, self._health.problems())
        state = replace(state, paused=False, paused_at=None, pause_reason=None, pause_reasons=())
        write_control(self._snapshots, state, now)
        self._hold_awake()
        request_id = f"runner:notice:resume:{now.strftime('%Y-%m-%dT%H:%M')}"
        for session in self._registry.sessions():
            send_notice(self._records, self._bus, session.agent_id, request_id, NOTICE, now)
        return FactoryStatusPresenter.of("running", HEADLINE, self._health.problems())

    def _hold_awake(self) -> None:
        """A failed hold never stops the resume; the `control` loop holds it again."""
        try:
            self._power.hold_awake(self._pid())
        except FactoryError as error:
            logger.warning("the Mac is not held awake: %s", error.message)
