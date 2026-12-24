"""AD-13: what one session cost a Story, and what the Story's sessions cost together.

A reading is cumulative for its session, so a Story counts the steps between its readings. A step where
the reading drops starts a new baseline and adds nothing: the status line lost its count, and the money
before the drop is already counted. A session that started after the Story's first reading began at $0,
so its first reading counts in full; a session that already ran is read once for its baseline first.
"""

from collections.abc import Sequence

# The money of one Story is list-price USD (AD-13), the same unit a meter reading reports.
PLACES = 4


def session_cost(readings: Sequence[float], *, starts_at_zero: bool = False) -> float:
    """The cost of one session across its readings, in order; a drop adds nothing and restarts."""
    total = 0.0
    previous = 0.0 if starts_at_zero and readings else None
    for reading in readings:
        if previous is not None and reading > previous:
            total += reading - previous
        previous = reading
    return round(total, PLACES)
