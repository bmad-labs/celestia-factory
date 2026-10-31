import logging
import time
from datetime import UTC, datetime

from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.sleep_gap import SLEEP_LOG, intervals
from celestia.shared.domain.types.awake_duration import AwakeDuration
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)


class SystemClockApi:
    """The Mac's own clocks; awake time leaves out every logged `runner.sleep` interval (AD-12)."""

    def __init__(self, records: RecordRepository) -> None:
        self._records = records

    def now(self) -> datetime:
        return datetime.now(UTC)

    def monotonic(self) -> float:
        return time.monotonic()

    def awake_since(self, moment: datetime) -> AwakeDuration:
        """A sleep log that does not read skips nothing: a clock never raises to its caller."""
        try:
            logged = self._records.records(SLEEP_LOG)
        except (FactoryError, OSError) as error:
            logger.warning("the sleep log did not read, every second counts as awake: %r", error)
            logged = []
        return AwakeDuration.between(moment, self.now(), intervals(logged))
