from datetime import datetime
from typing import Protocol

from celestia.shared.domain.types.awake_duration import AwakeDuration


class ClockApi(Protocol):
    """The runner's clocks: wall time for records, monotonic time for intervals, awake time for clocks."""

    def now(self) -> datetime:
        """The wall clock in UTC, the one every record's `time` uses."""
        ...

    def monotonic(self) -> float:
        """A clock that a suspend of the Mac does not move."""
        ...

    def awake_since(self, moment: datetime) -> AwakeDuration:
        """The time since `moment` with every logged `runner.sleep` interval skipped."""
        ...
