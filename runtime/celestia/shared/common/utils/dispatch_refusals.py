"""The consecutive refused dispatches of each Story, counted in memory by the delivery handler (AD-26).

Mutable by design, so it lives beside the other common utilities and not in `shared/domain/`. One worker
thread serializes every call, so the plain dict needs no lock. A restart builds a new counter; that only
delays a claimed row's first ring, because every other deadline comes from the records.
"""


class DispatchRefusals:
    """One count per Story of refusals in a row; a success clears it."""

    def __init__(self) -> None:
        self._counts: dict[str, int] = {}

    def refused(self, story_id: str) -> None:
        self._counts[story_id] = self._counts.get(story_id, 0) + 1

    def dispatched(self, story_id: str) -> None:
        self._counts.pop(story_id, None)

    def count(self, story_id: str) -> int:
        return self._counts.get(story_id, 0)
