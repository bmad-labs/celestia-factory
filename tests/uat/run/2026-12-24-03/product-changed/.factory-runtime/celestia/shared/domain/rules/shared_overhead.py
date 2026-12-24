"""AD-13: a day of shared-Agent cost, split across the Stories that were active that day.

The Delivery Manager, PO, Architect and Operations Director work for every Story at once, so their day
is overhead: it belongs to the Stories that had a move that day, or that were still running at local
midnight. A day with no active Story is nobody's, and no share is invented for it.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime

from celestia.shared.domain.enums.run_state import RUNNING_STATES, RunState

PLACES = 4


@dataclass(frozen=True)
class StoryMove:
    """One run-state change of a Story, as its state log records the moment and the target state."""

    moment: datetime
    state: str


def split_overhead(total_usd: float, story_ids: Sequence[str]) -> dict[str, float]:
    """Equal shares of a day's overhead; the last rounding remainder goes to the smallest Story id."""
    stories = sorted(set(story_ids))
    if not stories or total_usd <= 0:
        return {}
    share = round(total_usd / len(stories), PLACES)
    parts = {story_id: share for story_id in stories}
    parts[stories[0]] = round(total_usd - share * (len(stories) - 1), PLACES)
    return parts


def active_on_day(
    moves: Mapping[str, Sequence[StoryMove]], day_start: datetime, day_end: datetime
) -> tuple[str, ...]:
    """Every Story with a move in `[day_start, day_end)`, or a running state at `day_start`."""
    active = []
    for story_id, story_moves in moves.items():
        ordered = sorted(story_moves, key=lambda move: move.moment)
        if any(day_start <= move.moment < day_end for move in ordered):
            active.append(story_id)
            continue
        at_midnight = next((move.state for move in reversed(ordered) if move.moment < day_start), None)
        if _is_running(at_midnight):
            active.append(story_id)
    return tuple(sorted(active))


def _is_running(state: str | None) -> bool:
    try:
        return RunState(state) in RUNNING_STATES
    except ValueError:
        return False
