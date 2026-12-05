"""AD-13, `05-claude-code-integration/status-line.md`: the status-line JSON one reading is made of.

Claude Code sends its own document shape (`cost.total_cost_usd`, `context_window.used_percentage`,
`rate_limits.five_hour.used_percentage`); the meter file keeps the canonical field names of
`meter.schema.json`.
"""

import json
from collections.abc import Mapping
from datetime import UTC, datetime
from typing import Any

from celestia.shared.domain.entities.meter import MeterReading, RateWindow

# The three usage counts that make up the context: what Claude Code last sent, its cache write and its
# cache read. Output tokens are not context.
CONTEXT_USAGE_FIELDS = ("input_tokens", "cache_creation_input_tokens", "cache_read_input_tokens")


def parse(text: str) -> Mapping[str, Any] | None:
    """The status-line object, or None when the text is not one JSON object."""
    try:
        document = json.loads(text)
    except ValueError, RecursionError:
        return None
    return document if isinstance(document, Mapping) else None


def effort_of(document: Mapping[str, Any]) -> str | None:
    """The effort level Claude Code reports (`effort.level`, 2.1.119+); None when it reports none."""
    effort = document.get("effort")
    level = effort.get("level") if isinstance(effort, Mapping) else None
    return level if isinstance(level, str) and level else None


def reading_of(document: Mapping[str, Any], now: datetime) -> MeterReading | None:
    """The reading a status-line document reports, or None when it names no session or no cost."""
    session_id = document.get("session_id")
    cost_usd = _number(_dig(document, "cost", "total_cost_usd"))
    if not isinstance(session_id, str) or not session_id or cost_usd is None or cost_usd < 0:
        return None
    rate_limits = document.get("rate_limits")
    rate_limits = rate_limits if isinstance(rate_limits, Mapping) else {}
    prompt_cache = document.get("prompt_cache")
    prompt_cache = prompt_cache if isinstance(prompt_cache, Mapping) else {}
    context_window = document.get("context_window")
    context_window = context_window if isinstance(context_window, Mapping) else {}
    return MeterReading(
        session_id=session_id,
        cost_usd=float(cost_usd),
        written_at=now,
        model=_model(document),
        context_tokens=_context_tokens(context_window),
        context_used_pct=_number(context_window.get("used_percentage")),
        five_hour=_window(rate_limits.get("five_hour")),
        seven_day=_window(rate_limits.get("seven_day")),
        cache_write_tokens=_count(prompt_cache.get("cache_write_tokens")),
        recache_tokens_if_cold=_count(prompt_cache.get("recache_tokens_if_cold")),
    )


def _model(document: Mapping[str, Any]) -> str | None:
    model = document.get("model")
    if isinstance(model, str):
        return model or None
    if isinstance(model, Mapping):
        identifier = model.get("id")
        return identifier if isinstance(identifier, str) and identifier else None
    return None


def _context_tokens(context_window: Mapping[str, Any]) -> int | None:
    """The context size: the last usage's input and cache tokens, when the status line gives them."""
    usage = context_window.get("current_usage")
    if not isinstance(usage, Mapping):
        return None
    counts = [_count(usage.get(name)) for name in CONTEXT_USAGE_FIELDS]
    present = [count for count in counts if count is not None]
    return sum(present) if present else None


def _window(document: Any) -> RateWindow | None:
    """One plan window; its reset comes as Unix epoch seconds, and a window without one is no window."""
    if not isinstance(document, Mapping):
        return None
    used_pct = _number(document.get("used_percentage"))
    resets_at = _instant(document.get("resets_at"))
    if used_pct is None or resets_at is None:
        return None
    return RateWindow(used_pct=used_pct, resets_at=resets_at)


def _dig(document: Mapping[str, Any], *path: str) -> Any:
    value: Any = document
    for name in path:
        value = value.get(name) if isinstance(value, Mapping) else None
    return value


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def _count(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int) or value < 0:
        return None
    return value


def _instant(value: Any) -> datetime | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    try:
        return datetime.fromtimestamp(value, UTC)
    except OverflowError, OSError, ValueError:
        return None
