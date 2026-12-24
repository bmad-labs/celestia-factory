"""FR-23: the first loop of a local day puts one `daily-review` item in the Operations Director's inbox.

The runner only announces the day and wakes the Operations Director; the report itself is its work. One
item per local day: a later loop finds the day's request id and does nothing. A failed write wakes nobody,
so a lost notice is retried by the next loop rather than buried under a wake with no item.
"""

import logging
from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.daily_review import (
    DAILY_REVIEW,
    OPERATIONS_DIRECTOR,
    daily_request_id,
    daily_review_item,
)
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)


class AnnounceDailyReviewUseCase:
    """`loop`: one `daily-review` item per local day, then one wake."""

    def __init__(
        self,
        records: RecordRepository,
        bus: CommandBus,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._records = records
        self._bus = bus
        self._now = now

    def execute(self) -> None:
        now = self._now()
        day = now.astimezone().date().isoformat()
        log = inbox_log(OPERATIONS_DIRECTOR)
        if self._records.find_by_request_id(log, daily_request_id(day)) is not None:
            return
        item = daily_review_item(day, now)
        try:
            written = self._records.append(log, item)
        except (FactoryError, OSError) as error:
            logger.warning("%s: the daily review item did not write: %s", OPERATIONS_DIRECTOR, error)
            return
        if written.id != item.id:
            return
        try:
            self._bus.execute(WakeAgentCommand(OPERATIONS_DIRECTOR, DAILY_REVIEW))
        except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
            logger.warning("%s: the daily review wake failed: %r", OPERATIONS_DIRECTOR, error)
