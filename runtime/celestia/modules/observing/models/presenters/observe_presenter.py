from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ObservePresenter:
    """`data` of a `hook.*` answer: the records the runner wrote, by id."""

    kind: str
    ids: tuple[str, ...] = field(default_factory=tuple)

    @classmethod
    def written(cls, kind: str, record_id: str) -> ObservePresenter:
        return cls(kind, (record_id,))

    @classmethod
    def replayed(cls, kind: str, ids: list[str]) -> ObservePresenter:
        return cls(kind, tuple(ids))

    def to_data(self) -> dict[str, Any]:
        return {"recorded": len(self.ids), "kind": self.kind, "ids": list(self.ids)}
