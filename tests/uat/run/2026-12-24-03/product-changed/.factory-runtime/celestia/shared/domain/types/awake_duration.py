from collections.abc import Iterable
from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class AwakeDuration:
    """Elapsed time with logged sleep intervals removed (AD-12).

    A Factory clock measures how long the Mac was awake, not how much wall time passed: a help step or
    an Escalation deadline must not run out while the Mac sleeps.
    """

    seconds: float

    @classmethod
    def between(
        cls, start: datetime, end: datetime, sleeps: Iterable[tuple[datetime, datetime]]
    ) -> AwakeDuration:
        """The time from `start` to `end`, leaving out every logged sleep that overlaps it."""
        asleep = sum(_overlap(start, end, slept_from, slept_to) for slept_from, slept_to in sleeps)
        return cls(max(0.0, (end - start).total_seconds() - asleep))

    @property
    def total_seconds(self) -> float:
        return self.seconds


def _overlap(start: datetime, end: datetime, slept_from: datetime, slept_to: datetime) -> float:
    """The seconds of one logged interval inside the span; an interval outside it adds none."""
    first = max(start, slept_from)
    last = min(end, slept_to)
    return max(0.0, (last - first).total_seconds())
