from dataclasses import dataclass


@dataclass(frozen=True)
class RecordRunCostRequest:
    """One run-state move whose cost reading is due; `request_id` is the move record's own key."""

    story_id: str
    state: str
    request_id: str
