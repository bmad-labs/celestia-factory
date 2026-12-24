"""Which health problems are history: older than the TTL, and where their line goes."""

from datetime import UTC, datetime, timedelta

from celestia.shared.domain.types.health_problem import HealthProblem

ARCHIVE_FOLDER = "archive/health-problems"


def stale(problem: HealthProblem, now: datetime, ttl: timedelta) -> bool:
    """True when the problem has been open longer than `ttl`."""
    return now - problem.since > ttl


def health_archive_file(now: datetime) -> str:
    """`.factory/archive/health-problems/<YYYY-MM-DD>.jsonl`, named by the UTC day of the archive.

    Not `archive/health/`: that folder is the rollover archive of `health.jsonl`, and a reader there
    expects digest records.
    """
    return f"{ARCHIVE_FOLDER}/{now.astimezone(UTC):%Y-%m-%d}.jsonl"
