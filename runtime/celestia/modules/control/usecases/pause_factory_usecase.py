import logging
from collections.abc import Callable
from dataclasses import dataclass, replace
from datetime import UTC, datetime

from celestia.modules.control.models.presenters.factory_status_presenter import FactoryStatusPresenter
from celestia.modules.control.models.requests.pause_factory_request import PauseFactoryRequest
from celestia.modules.control.usecases.control_file import read_control, write_control
from celestia.modules.control.usecases.notices import send_notice
from celestia.modules.control.usecases.pause_terms import NOTICE, REASON, SCOPE
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.power_api import PowerApi
from celestia.shared.domain.entities.control import DEFAULT_PAUSE_REASON
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.utils.factory_error import FactoryError

HEADLINE = "Paused. Every Agent finishes its current step, then waits."

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class PauseTerms:
    """Why the Factory pauses, in the words the User reads and in the notice request id.

    `scope` keeps a runner pause for a plan limit apart from a User pause in the same minute.
    """

    scope: str = SCOPE
    reason: str = REASON
    notice: str = NOTICE
    replace_existing: bool = False


USER_PAUSE = PauseTerms()


class PauseFactoryUseCase:
    """`control.pause`: record the pause, release `caffeinate`, and tell every Agent (AD-1, AD-12).

    Running work finishes its step; no new Story starts, because the claim rule reads this state
    (`CF410`, AD-13). A plan limit pauses through the same use case, with its own `PauseTerms`.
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

    def execute(self, request: PauseFactoryRequest, terms: PauseTerms = USER_PAUSE) -> FactoryStatusPresenter:
        now = self._now()
        state = read_control(self._snapshots)
        # The User's own pause always writes its reason. A runner pause fills an open Factory, hands
        # over from another runner pause when asked, and never overwrites the User's words.
        if (
            terms.scope == SCOPE
            or not state.paused
            or terms.replace_existing
            and state.pause_reason != DEFAULT_PAUSE_REASON
        ):
            reason = terms.reason
        else:
            reason = state.pause_reason or terms.reason
        state = replace(state, paused=True, paused_at=now, pause_reason=reason)
        write_control(self._snapshots, state, now, terms.reason)
        self._release_awake()
        request_id = f"runner:notice:{terms.scope}:{now.strftime('%Y-%m-%dT%H:%M')}"
        for session in self._registry.sessions():
            send_notice(self._records, self._bus, session.agent_id, request_id, terms.notice, now)
        return FactoryStatusPresenter.of("paused", HEADLINE, self._health.problems())

    def _release_awake(self) -> None:
        """A failed release never stops the pause; the `control` loop releases it again."""
        try:
            self._power.release_awake()
        except FactoryError as error:
            logger.warning("the Mac was not released from `caffeinate`: %s", error.message)
