import logging
from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.metering.models.requests.record_run_cost_request import RecordRunCostRequest
from celestia.modules.metering.models.responses.cost_presenter import CostPresenter
from celestia.modules.metering.usecases.cost_inputs import (
    newest_starts,
    session_starts,
    story_sessions,
)
from celestia.shared.domain.entities.meter import MeterReading
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.run import Run
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.meter_repository import MeterRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.record_files import record_source
from celestia.utils.factory_error import FactoryError

COST = "cost"
RUN_STATE = "run-state"
COST_READING = "cost.reading"
RUNNER = "runner"
PROBLEM = "cost:{story_id}"
PROBLEM_MESSAGE = "the {state} cost reading for Story {story_id} was not written: {error}"

logger = logging.getLogger(__name__)


class RecordRunCostUseCase:
    """AD-13: one `cost.reading` for a Story at one run-state change.

    The record is keyed by the move's own request id, so a replay of that move writes nothing. It holds
    one entry per session that worked on the Story and has a meter file: the Lab's Dev Agent and App
    Validator, and the Review Lead whose reading covers the PR. A Story whose sessions have no meter
    file yet writes no record at all, because a reading with no entry says less than none.

    A write that fails opens the health problem `cost:<story-id>`, and the next reading that lands closes
    it: a window whose reading was lost is visible in `celestia status` until a later move covers it.
    """

    def __init__(
        self,
        meters: MeterRepository,
        records: RecordRepository,
        health: HealthProblemRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._meters = meters
        self._records = records
        self._health = health
        self._now = now

    def execute(self, request: RecordRunCostRequest) -> CostPresenter:
        """The reading, or none when the store cannot take it: the Story's health problem then names it."""
        try:
            return self._execute(request)
        except (FactoryError, OSError) as error:
            self._open_problem(request, error)
            return CostPresenter(request.story_id, request.state)

    def _execute(self, request: RecordRunCostRequest) -> CostPresenter:
        path = record_source(COST, story_id=request.story_id) or ""
        request_id = f"runner:cost:{request.request_id}"
        earlier = self._records.find_by_request_id(path, request_id)
        if earlier is not None:
            self._close_problem(request.story_id)
            return CostPresenter(
                request.story_id,
                request.state,
                earlier.id,
                len(earlier.fields.get("readings") or ()),
            )
        readings = self._readings(request.story_id)
        if not readings:
            return CostPresenter(request.story_id, request.state)
        record = self._records.append(
            path,
            Record.create(
                RUNNER,
                COST_READING,
                request_id,
                {"story_id": request.story_id, "state": request.state, "readings": readings},
                self._now(),
            ),
        )
        self._close_problem(request.story_id)
        return CostPresenter(request.story_id, request.state, record.id, len(readings))

    def _readings(self, story_id: str) -> list[dict[str, object]]:
        """One entry per session that worked on the Story and has a reading."""
        run = self._run(story_id)
        starts = newest_starts(story_sessions(self._session_starts(), story_id, run.lab_id))
        current = {reading.session_id: reading for reading in self._meters.readings()}
        return [
            entry
            for entry in (_entry(start.session_id, start.agent_id, current) for start in starts)
            if entry is not None
        ]

    def _run(self, story_id: str) -> Run:
        """The Story's run, read for the Lab that holds it; a log that cannot be read holds no Lab."""
        path = record_source(RUN_STATE, story_id=story_id) or ""
        try:
            return Run.from_records(self._records.records(path))
        except (FactoryError, OSError) as error:
            logger.warning("%s: the run state log did not read for the cost reading: %r", story_id, error)
            return Run(story_id, None)

    def _session_starts(self):
        try:
            return session_starts(self._records)
        except (FactoryError, OSError) as error:
            logger.warning("the session logs did not read for the cost reading: %r", error)
            return ()

    def _open_problem(self, request: RecordRunCostRequest, error: Exception) -> None:
        """A lost reading is visible until a later one lands; a failed health write still logs only."""
        try:
            self._health.add(
                PROBLEM.format(story_id=request.story_id),
                PROBLEM_MESSAGE.format(state=request.state, story_id=request.story_id, error=error),
                self._now(),
            )
        except (FactoryError, OSError) as failure:
            logger.warning("%s: the cost problem was not opened: %r", request.story_id, failure)

    def _close_problem(self, story_id: str) -> None:
        try:
            self._health.remove(PROBLEM.format(story_id=story_id))
        except (FactoryError, OSError) as error:
            logger.warning("%s: the cost problem was not closed: %r", story_id, error)


def _entry(session_id: str, agent_id: str, current: dict[str, MeterReading]) -> dict[str, object] | None:
    """The session's entry, with the two cache counts the status line reported, when it reported them."""
    reading = current.get(session_id)
    if reading is None:
        return None
    entry: dict[str, object] = {
        "session_id": session_id,
        "agent_id": agent_id,
        "cost_usd": reading.cost_usd,
    }
    if reading.cache_write_tokens is not None:
        entry["cache_write_tokens"] = reading.cache_write_tokens
    if reading.recache_tokens_if_cold is not None:
        entry["recache_tokens_if_cold"] = reading.recache_tokens_if_cold
    return entry
