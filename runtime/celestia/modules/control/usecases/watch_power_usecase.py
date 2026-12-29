import logging
import os
from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.control.models.requests.watch_power_request import WatchPowerRequest
from celestia.modules.control.usecases.control_file import read_control
from celestia.shared.domain.apis.power_api import PowerApi
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.utils.factory_error import FactoryError

# One problem key for the whole battery period: `celestia status` prints it, and AC power closes it.
BATTERY_PROBLEM = "battery"
BATTERY_WARNING = "The Mac runs on battery power. Plug it in: macOS can sleep the Factory while it works."

logger = logging.getLogger(__name__)


class WatchPowerUseCase:
    """`loop`: hold `caffeinate` while the Factory runs and is not paused, and warn once per battery period.

    `warn_on_battery = false` in `factory.toml` turns only the warning off, and closes an open one.
    `control.start` already holds it; this entry keeps that true. It releases the holder on pause, takes
    it again on resume, and replaces a `caffeinate` that died (AD-1, AD-12).
    """

    def __init__(
        self,
        power: PowerApi,
        snapshots: SnapshotRepository,
        health: HealthProblemRepository,
        config: ConfigRepository,
        pid: Callable[[], int] = os.getpid,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._power = power
        self._snapshots = snapshots
        self._health = health
        self._config = config
        self._pid = pid
        self._now = now

    def execute(self, request: WatchPowerRequest) -> None:
        if read_control(self._snapshots).paused:
            self._power.release_awake()
        else:
            self._hold()
        self._warn_on_battery()

    def _hold(self) -> None:
        """A failed hold never stops the loop; the next minute tries again."""
        try:
            self._power.hold_awake(self._pid())
        except FactoryError as error:
            logger.warning("the Mac is not held awake: %s", error.message)

    def _warn_on_battery(self) -> None:
        """A source that does not read warns nothing: a false warning is worse than none."""
        try:
            on_battery = self._wanted() and self._power.on_battery()
        except FactoryError as error:
            logger.warning("the power source did not read, the User is not warned: %s", error.message)
            return
        try:
            self._set_battery_problem(on_battery)
        except OSError as error:
            logger.warning("could not update the health problem list: %r", error)

    def _wanted(self) -> bool:
        """Settings that do not read keep the default: the User is warned."""
        try:
            return self._config.load().factory.warn_on_battery
        except FactoryError as error:
            logger.warning("factory.toml did not read, the battery warning stays on: %s", error.message)
            return True

    def _set_battery_problem(self, on_battery: bool) -> None:
        """One problem per battery period: added when the Mac leaves AC, closed when it returns or the User wants none."""
        open_problem = any(problem.key == BATTERY_PROBLEM for problem in self._health.problems())
        if on_battery and not open_problem:
            self._health.add(BATTERY_PROBLEM, BATTERY_WARNING, self._now())
        elif not on_battery and open_problem:
            self._health.remove(BATTERY_PROBLEM)
