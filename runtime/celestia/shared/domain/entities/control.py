from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

DEFAULT_PAUSE_REASON = "User asked"


@dataclass(frozen=True)
class ControlState:
    """`.factory/control.json`: the User's switches (AD-1, AD-12).

    A missing file means a running Factory with no Agent held, which is what a fresh product repo has
    until `control.*` writes it.
    """

    paused: bool = False
    holds: frozenset[str] = frozenset()
    # Present only while paused: when, and in plain words why (06-data-modeling `control.jsonc`).
    paused_at: datetime | None = None
    pause_reason: str | None = None

    @classmethod
    def from_document(cls, document: Any) -> ControlState:
        """The state of one `control.json`; a document that is not an object counts as running."""
        if not isinstance(document, Mapping):
            return cls()
        holds = document.get("holds")
        reason = document.get("pause_reason")
        return cls(
            paused=document.get("paused") is True,
            holds=frozenset(hold for hold in holds if isinstance(hold, str))
            if isinstance(holds, list)
            else frozenset(),
            paused_at=_moment(document.get("paused_at")),
            pause_reason=reason if isinstance(reason, str) and reason else None,
        )

    def to_document(self, now: datetime, pause_reason: str = DEFAULT_PAUSE_REASON) -> dict[str, Any]:
        """The whole file: the switches, `paused_at` and `pause_reason` only while paused."""
        document: dict[str, Any] = {
            "paused": self.paused,
            "holds": sorted(self.holds),
            "updated_at": _date(now),
        }
        if self.paused:
            document["paused_at"] = _date(self.paused_at or now)
            document["pause_reason"] = self.pause_reason or pause_reason
        return document

    def is_held(self, agent_id: str) -> bool:
        """True when the User holds this Agent: no `send-keys` wake reaches its pane."""
        return agent_id in self.holds


def _moment(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return None


def _date(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
