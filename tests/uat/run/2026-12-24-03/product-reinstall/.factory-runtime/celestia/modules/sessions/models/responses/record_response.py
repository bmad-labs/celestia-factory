from dataclasses import dataclass


@dataclass(frozen=True)
class RecordResponse:
    """`agent.turn.done`'s answer: the id of the `turn.ended` record it wrote (`_api.json`)."""

    record_id: str

    def to_data(self) -> dict[str, str]:
        return {"record_id": self.record_id}
