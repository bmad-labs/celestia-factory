import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime

from celestia.modules.control.commands.pause_factory_command import PauseFactoryCommand
from celestia.modules.metering.models.requests.handle_rate_limit_request import HandleRateLimitRequest
from celestia.modules.metering.models.responses.meter_response import MeterResponse
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.budget import Budget
from celestia.shared.domain.entities.meter import moment_of
from celestia.shared.domain.enums.budget_guard import BudgetGuard
from celestia.shared.domain.enums.budget_guard_reason import BudgetGuardReason
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.meter_repository import MeterRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.utils.factory_error import FactoryError

RATE_LIMIT = "rate_limit"
SCOPE = "rate-limit"
REASON = "The plan rate limit was reached; the Factory waits for the reset."
NOTICE = "The plan rate limit is reached: finish your current step, then wait for the reset."
BUDGET = "budget.json"

logger = logging.getLogger(__name__)


class HandleRateLimitUseCase:
    """`hook.stop-failure`: a plan limit is a wait, never a crash (AD-13, R10).

    On `rate_limit` the Factory pauses every Agent until the earliest `resets_at` it knows, from the
    hook or from the meter readings. The wait's end is recorded in `budget.json` so the meter pass can
    resume the Factory after it. Any other failure is only logged: the runner never treats it as an
    exit and never touches the pause.
    """

    def __init__(
        self,
        bus: CommandBus,
        meters: MeterRepository,
        snapshots: SnapshotRepository,
        config: ConfigRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._bus = bus
        self._meters = meters
        self._snapshots = snapshots
        self._config = config
        self._now = now

    def execute(self, request: HandleRateLimitRequest) -> MeterResponse:
        if request.error != RATE_LIMIT:
            logger.warning(
                "%s: the turn failed with %r; not a plan limit, so nothing pauses",
                request.session_id,
                request.error,
            )
            return MeterResponse()
        now = self._now()
        until = moment_of(request.resets_at) or self._earliest_reset(now)
        # The pause comes first: recording its end is the half that can be lost.
        self._bus.execute(PauseFactoryCommand(SCOPE, REASON, NOTICE))
        self._record(until, now)
        return MeterResponse(guard=str(BudgetGuard.RATE_LIMITED))

    def _earliest_reset(self, now: datetime) -> datetime | None:
        """The earliest plan window reset still ahead, across every reading the runner can see."""
        resets = [
            window.resets_at
            for reading in self._meters.readings()
            for window in (reading.five_hour, reading.seven_day)
            if window is not None and window.resets_at > now
        ]
        return min(resets) if resets else None

    def _record(self, until: datetime | None, now: datetime) -> None:
        """Put `rate_limited_until` in `budget.json`; a budget the pass will write needs no record."""
        try:
            budget = self._stored() or self._empty_budget(now)
            if budget is None:
                return
            waited = replace(
                budget,
                guard=BudgetGuard.RATE_LIMITED,
                guard_reason=BudgetGuardReason.PLAN,
                rate_limited_until=until,
                updated_at=now,
            )
            self._snapshots.replace(BUDGET, waited.to_document())
        except (FactoryError, OSError, ValueError) as error:
            logger.warning(
                "the rate-limit wait was not recorded in %s; it ends only when the User resumes: %r",
                BUDGET,
                error,
            )

    def _stored(self) -> Budget | None:
        try:
            return Budget.from_document(self._snapshots.read(BUDGET))
        except (OSError, ValueError) as error:
            logger.warning("%s did not read: %r", BUDGET, error)
            return None

    def _empty_budget(self, now: datetime) -> Budget | None:
        try:
            line = float(self._config.load().factory.budget_usd_per_day)
        except (FactoryError, OSError, ValueError) as error:
            logger.warning("the daily budget did not read; the wait has no recorded end: %r", error)
            return None
        return Budget(
            day=now.astimezone().date().isoformat(),
            budget_usd=line,
            spent_usd=0.0,
            by_role={},
            guard=BudgetGuard.NORMAL,
            updated_at=now,
        )
