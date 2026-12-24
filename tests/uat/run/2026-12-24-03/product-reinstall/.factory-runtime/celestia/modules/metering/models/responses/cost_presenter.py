from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class CostPresenter:
    """`data` of a cost write: the record it wrote, the Story and the state or summary it holds."""

    story_id: str
    state: str
    record_id: str | None = None
    readings: int = 0

    def to_data(self) -> dict[str, Any]:
        return {
            "story_id": self.story_id,
            "state": self.state,
            "record_id": self.record_id,
            "readings": self.readings,
        }
