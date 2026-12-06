"""`loop`: a health problem older than HEALTH_PROBLEM_TTL_HOURS moves to `archive/health/`."""

import logging
from datetime import datetime, timedelta

from celestia.modules.clocks.models.requests.archive_stale_health_request import (
    ArchiveStaleHealthRequest,
)
from celestia.modules.clocks.models.responses.clock_response import ClockResponse
from celestia.shared.domain.apis.clock_api import ClockApi
from celestia.shared.domain.constants.limits import HEALTH_PROBLEM_TTL_HOURS
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.health_age import health_archive_file, stale
from celestia.shared.domain.rules.health_digest import OBLIGATION_KEY
from celestia.shared.domain.types.health_problem import HealthProblem

TTL = timedelta(hours=HEALTH_PROBLEM_TTL_HOURS)

logger = logging.getLogger(__name__)


class ArchiveStaleHealthUseCase:
    """`loop`: one history line per problem older than the TTL, then the problem leaves `health.json`.

    Some problems are current-state checks whose own writer closes them; others are one-shot diagnostics
    that nobody closes. Without this move such a diagnostic stays in `registry/health.json` forever, and a
    fault that was fixed reads as current. A problem younger than the TTL stays: it is today's news.
    """

    def __init__(self, health: HealthProblemRepository, records: RecordRepository, clock: ClockApi) -> None:
        self._health = health
        self._records = records
        self._clock = clock

    def execute(self, request: ArchiveStaleHealthRequest) -> ClockResponse:
        now = self._clock.now()
        path = health_archive_file(now)
        archived = 0
        for problem in self._health.problems():
            if problem.key.startswith(OBLIGATION_KEY):
                # The sweep owns the lifetime of an obligation problem; it closes when the row settles.
                continue
            if not stale(problem, now, TTL):
                continue
            self._records.append_history(path, _fields(problem, now))
            self._health.remove(problem.key)
            archived += 1
        if archived:
            logger.info("archived %d stale health problem(s) to %s", archived, path)
        return ClockResponse(())


def _fields(problem: HealthProblem, archived_at: datetime) -> dict[str, str]:
    return {
        "key": problem.key,
        "message": problem.message,
        "since": problem.since.isoformat(),
        "archived_at": archived_at.isoformat(),
    }
