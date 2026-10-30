import asyncio
import logging
from collections.abc import Callable, Sequence
from concurrent.futures import Executor
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from celestia.shared.domain.constants.timings import TIMER_FAILURES_BEFORE_HEALTH_PROBLEM
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.utils.factory_error import FactoryError

# Key prefix of the health problem a failing timer entry opens: `timer:<entry>`.
TIMER_PROBLEM_PREFIX = "timer:"

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class TimerEntry:
    """One controller entry a timer runs, named `<module>.<timer>`."""

    name: str
    run: Callable[[], object]


class Timer:
    """Waits `interval`, then runs its entries on the runner's worker thread, forever.

    The first run is one interval after start, so a slow first `loop` (a clone) never holds the
    worker while the User's first `control.start` waits. An entry that fails never stops the timer
    or the other entries. After TIMER_FAILURES_BEFORE_HEALTH_PROBLEM failed runs in a row it opens
    health problem `timer:<entry>`; any good run closes it, also one left by an earlier runner.
    """

    def __init__(
        self,
        interval: timedelta,
        entries: Sequence[TimerEntry],
        executor: Executor,
        health: HealthProblemRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._interval = interval
        self.entries = entries
        self._executor = executor
        self._health = health
        self._now = now
        self._failures: dict[str, int] = {}

    async def run_forever(self) -> None:
        loop = asyncio.get_running_loop()
        while True:
            await asyncio.sleep(self._interval.total_seconds())
            await loop.run_in_executor(self._executor, self.fire)

    def fire(self) -> None:
        for entry in self.entries:
            self._fire_entry(entry)

    def _fire_entry(self, entry: TimerEntry) -> None:
        key = f"{TIMER_PROBLEM_PREFIX}{entry.name}"
        try:
            entry.run()
        except Exception as error:  # a failed entry must not stop the runner
            logger.exception("timer entry %s failed", entry.name)
            failures = self._failures.get(entry.name, 0) + 1
            self._failures[entry.name] = failures
            if failures >= TIMER_FAILURES_BEFORE_HEALTH_PROBLEM:
                message = f"{entry.name} failed {failures} times in a row: {_describe(error)}"
                self._record_health(lambda: self._health.add(key, message, self._now()))
            return
        self._failures.pop(entry.name, None)
        self._record_health(lambda: self._health.remove(key))

    def _record_health(self, write: Callable[[], None]) -> None:
        try:
            write()
        except Exception:  # a broken health file must not stop the timer
            logger.exception("could not update the runner health problem list")


def _describe(error: Exception) -> str:
    if isinstance(error, FactoryError):
        return f"{error.error_code.code} {error.message}"
    return f"{type(error).__name__}: {error}"
