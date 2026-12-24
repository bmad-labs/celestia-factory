"""AD-13: the meter reading a status line writes, and the per-session baselines the runner keeps.

A reading is what one Claude Code status line reports; `cost_usd` is cumulative for the session, so
the runner subtracts a baseline to get the spend of the day. Shapes:
`05-claude-code-integration/meter.schema.json`.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any


@dataclass(frozen=True)
class RateWindow:
    """One plan window: `<used> %`, and the moment it resets (Unix epoch seconds in a meter file)."""

    used_pct: float
    resets_at: datetime

    def to_document(self, epoch: bool = False) -> dict[str, Any]:
        """The window as a meter file writes it (`epoch`) or as `budget.json` writes it."""
        resets_at = int(self.resets_at.timestamp()) if epoch else _date(self.resets_at)
        return {"used_pct": self.used_pct, "resets_at": resets_at}

    @classmethod
    def from_document(cls, document: Any) -> RateWindow | None:
        """The window, or None when a field is missing or not a number."""
        if not isinstance(document, Mapping):
            return None
        used_pct = document.get("used_pct")
        resets_at = moment_of(document.get("resets_at"))
        if not isinstance(used_pct, int | float) or isinstance(used_pct, bool) or resets_at is None:
            return None
        return cls(float(used_pct), resets_at)


@dataclass(frozen=True)
class MeterReading:
    """`meter/<session_id>.json`: what one status line reported for one session."""

    session_id: str
    cost_usd: float
    written_at: datetime
    model: str | None = None
    context_tokens: int | None = None
    context_used_pct: float | None = None
    five_hour: RateWindow | None = None
    seven_day: RateWindow | None = None
    cache_write_tokens: int | None = None
    recache_tokens_if_cold: int | None = None

    def to_document(self) -> dict[str, Any]:
        """The file: the three required fields, then each field the status line gave."""
        document: dict[str, Any] = {
            "session_id": self.session_id,
            "cost_usd": self.cost_usd,
            "written_at": _date(self.written_at),
        }
        if self.model is not None:
            document["model"] = self.model
        if self.context_tokens is not None:
            document["context_tokens"] = self.context_tokens
        if self.context_used_pct is not None:
            document["context_used_pct"] = self.context_used_pct
        if self.five_hour is not None:
            document["five_hour"] = self.five_hour.to_document(epoch=True)
        if self.seven_day is not None:
            document["seven_day"] = self.seven_day.to_document(epoch=True)
        if self.cache_write_tokens is not None:
            document["cache_write_tokens"] = self.cache_write_tokens
        if self.recache_tokens_if_cold is not None:
            document["recache_tokens_if_cold"] = self.recache_tokens_if_cold
        return document

    @classmethod
    def from_document(cls, document: Any) -> MeterReading | None:
        """The reading, or None when the file is not one (a half-written file, a foreign document)."""
        if not isinstance(document, Mapping):
            return None
        session_id = document.get("session_id")
        cost_usd = document.get("cost_usd")
        written_at = moment_of(document.get("written_at"))
        if not isinstance(session_id, str) or not session_id or written_at is None:
            return None
        if not isinstance(cost_usd, int | float) or isinstance(cost_usd, bool) or cost_usd < 0:
            return None
        return cls(
            session_id=session_id,
            cost_usd=float(cost_usd),
            written_at=written_at,
            model=document.get("model") if isinstance(document.get("model"), str) else None,
            context_tokens=_count(document.get("context_tokens")),
            context_used_pct=_number(document.get("context_used_pct")),
            five_hour=RateWindow.from_document(document.get("five_hour")),
            seven_day=RateWindow.from_document(document.get("seven_day")),
            cache_write_tokens=_count(document.get("cache_write_tokens")),
            recache_tokens_if_cold=_count(document.get("recache_tokens_if_cold")),
        )

    def is_fresh(self, now: datetime, max_age: timedelta) -> bool:
        """True when the guards may use it; a reading stamped ahead of the clock counts as fresh."""
        return now - self.written_at <= max_age


@dataclass(frozen=True)
class MeterBaseline:
    """What one session cost when the day started, or when its reading dropped to a new baseline."""

    cost_usd: float
    baseline_usd: float
    day: str
    role: str | None = None

    def spend_usd(self) -> float:
        return round(max(0.0, self.cost_usd - self.baseline_usd), 4)


@dataclass(frozen=True)
class MeterState:
    """`registry/meter.json`: the runner's own baselines, one per session id (AD-13)."""

    day: str
    sessions: Mapping[str, MeterBaseline]

    def to_document(self) -> dict[str, Any]:
        return {
            "day": self.day,
            "sessions": {
                session_id: {
                    "cost_usd": baseline.cost_usd,
                    "baseline_usd": baseline.baseline_usd,
                    "day": baseline.day,
                    **({"role": baseline.role} if baseline.role is not None else {}),
                }
                for session_id, baseline in self.sessions.items()
            },
        }

    @classmethod
    def from_document(cls, document: Any) -> MeterState | None:
        """The state, or None when the file is not one; a broken entry is dropped, never raised."""
        if not isinstance(document, Mapping) or not isinstance(document.get("day"), str):
            return None
        entries = document.get("sessions")
        baselines: dict[str, MeterBaseline] = {}
        if isinstance(entries, Mapping):
            for session_id, entry in entries.items():
                baseline = _baseline(entry)
                if isinstance(session_id, str) and baseline is not None:
                    baselines[session_id] = baseline
        return cls(document["day"], baselines)


def _baseline(document: Any) -> MeterBaseline | None:
    if not isinstance(document, Mapping):
        return None
    cost_usd = _number(document.get("cost_usd"))
    baseline_usd = _number(document.get("baseline_usd"))
    day = document.get("day")
    if cost_usd is None or baseline_usd is None or not isinstance(day, str):
        return None
    role = document.get("role")
    return MeterBaseline(cost_usd, baseline_usd, day, role if isinstance(role, str) else None)


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def _count(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def moment_of(value: Any) -> datetime | None:
    """An ISO-8601 date, or the Unix epoch seconds a meter file gives `resets_at`."""
    if isinstance(value, bool):
        return None
    if isinstance(value, int | float):
        try:
            return datetime.fromtimestamp(value, UTC)
        except OverflowError, OSError, ValueError:
            return None
    if not isinstance(value, str):
        return None
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return None
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)


def _date(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
