import math
from datetime import UTC, datetime

from celestia.modules.sessions.models.requests.recover_after_sleep_request import (
    RecoverAfterSleepRequest,
)
from celestia.modules.sessions.models.responses.tick_response import TickResponse
from celestia.shared.domain.apis.clock_api import ClockApi
from celestia.shared.domain.constants.timings import SLEEP_GAP
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.sleep_gap import SLEEP_KIND, SLEEP_LOG, slept_seconds

RUNNER = "runner"


class RecoverAfterSleepUseCase:
    """`tick`: log a wall-clock gap as one `runner.sleep`, the interval every Factory clock skips (AD-12).

    A gap is the wall clock ahead of the monotonic clock, which no ordinary tick can produce. The
    `sessions.refresh-status` entry that follows on the same tick is the recovery pass: it re-reads every
    `claude` pid and status and resumes each session that died. The record is written first, so the
    interval is durable before any session comes back.
    """

    def __init__(self, clock: ClockApi, records: RecordRepository) -> None:
        self._clock = clock
        self._records = records
        # The reading of the last tick; the first tick of a runner process has none and logs nothing.
        self._last: tuple[datetime, float] | None = None

    def execute(self, request: RecoverAfterSleepRequest) -> TickResponse:
        wall, monotonic = self._clock.now(), self._clock.monotonic()
        previous, self._last = self._last, (wall, monotonic)
        if previous is None:
            return TickResponse()
        slept = slept_seconds(previous[0], previous[1], wall, monotonic)
        if slept <= SLEEP_GAP.total_seconds():
            return TickResponse()
        seconds = math.ceil((wall - previous[0]).total_seconds())
        self._records.append(SLEEP_LOG, self._sleep_record(previous[0], wall, seconds))
        return TickResponse(sleep_seconds=seconds)

    def _sleep_record(self, slept_from: datetime, slept_to: datetime, seconds: int) -> Record:
        """The interval, with the request id the design's example uses: `runner:sleep:<from to the minute>`."""
        request_id = f"runner:sleep:{_stamp(slept_from, '%Y-%m-%dT%H:%M')}"
        fields = {"from": _stamp(slept_from), "to": _stamp(slept_to), "seconds": seconds}
        return Record.create(RUNNER, SLEEP_KIND, request_id, fields, slept_to)


def _stamp(moment: datetime, pattern: str = "%Y-%m-%dT%H:%M:%SZ") -> str:
    return moment.astimezone(UTC).strftime(pattern)
