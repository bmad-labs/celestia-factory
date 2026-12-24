"""The two clocks of one runner loop, and the sleep intervals they show (AD-12)."""

from collections.abc import Iterable
from datetime import UTC, datetime

from celestia.shared.domain.entities.record import Record

# The sleep log under `.factory/`; every Factory clock reads the intervals from it.
SLEEP_LOG = "runner/sleeps.jsonl"
SLEEP_KIND = "runner.sleep"


def slept_seconds(
    wall_before: datetime, monotonic_before: float, wall_now: datetime, monotonic_now: float
) -> float:
    """How much the wall clock ran ahead of the monotonic clock since the last loop.

    A suspend moves the wall clock and leaves the monotonic clock behind, so the difference is the time
    the Mac slept. A normal loop answers about zero, and a wall clock set back answers a negative number.
    """
    return (wall_now - wall_before).total_seconds() - (monotonic_now - monotonic_before)


def intervals(records: Iterable[Record]) -> list[tuple[datetime, datetime]]:
    """The logged sleep intervals in UTC; a line whose dates do not read is skipped."""
    found = []
    for record in records:
        if record.kind != SLEEP_KIND:
            continue
        slept_from = _moment(record.fields.get("from"))
        slept_to = _moment(record.fields.get("to"))
        if slept_from is None or slept_to is None or slept_to < slept_from:
            continue
        found.append((slept_from, slept_to))
    return found


def _moment(value: object) -> datetime | None:
    """One logged date in UTC, or None when the field is not a date; a line without an offset is UTC."""
    if not isinstance(value, str):
        return None
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return None
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)
