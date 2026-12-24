from dataclasses import dataclass


@dataclass(frozen=True)
class SummarizeStoryCostRequest:
    """The Story that just merged, whose `cost.summary` is due."""

    story_id: str
