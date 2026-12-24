import uuid
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from types import MappingProxyType
from typing import Any

ENVELOPE_FIELDS = ("id", "time", "agent", "kind", "request_id")
# Minted per call, so a repeat of the same write differs only in these.
MINTED_FIELDS = frozenset({"id", "time"})


@dataclass(frozen=True)
class Record:
    """One `.factory/` log line: the envelope (D6) plus the kind's own fields, flat. Immutable once appended."""

    id: str
    time: str
    agent: str
    kind: str
    request_id: str
    fields: Mapping[str, Any]

    @classmethod
    def create(
        cls, agent: str, kind: str, request_id: str, fields: Mapping[str, Any], now: datetime
    ) -> Record:
        """A new record with a UUIDv7 id and `now` as ISO-8601 UTC."""
        time = now.astimezone(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z")
        return cls(str(uuid.uuid7()), time, agent, kind, request_id, MappingProxyType(dict(fields)))

    @classmethod
    def from_dict(cls, document: Mapping[str, Any]) -> Record:
        envelope = {name: document[name] for name in ENVELOPE_FIELDS}
        kind_fields = {name: value for name, value in document.items() if name not in ENVELOPE_FIELDS}
        return cls(**envelope, fields=MappingProxyType(kind_fields))

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "time": self.time,
            "agent": self.agent,
            "kind": self.kind,
            "request_id": self.request_id,
            **self.fields,
        }

    def same_content(self, other: Record) -> bool:
        """True when both carry the same write: every field but the minted id and time."""
        return _content(self) == _content(other)


def _content(record: Record) -> dict[str, Any]:
    return {name: value for name, value in record.to_dict().items() if name not in MINTED_FIELDS}
