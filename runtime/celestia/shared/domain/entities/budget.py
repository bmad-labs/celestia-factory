"""AD-13: `.factory/budget.json`, today's spend and the guard that follows it.

Shape and field notes: `06-data-modeling/budget.jsonc`. `budget_usd` is copied at day start, so a
config change during the day never moves the line the guard compares against.
"""

from collections.abc import Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

from celestia.shared.domain.entities.meter import RateWindow
from celestia.shared.domain.enums.budget_guard import BudgetGuard
from celestia.shared.domain.enums.budget_guard_reason import BudgetGuardReason


@dataclass(frozen=True)
class Budget:
    """One `budget.json`: the day, the line, what is spent, and the guard that follows."""

    day: str
    budget_usd: float
    spent_usd: float
    by_role: Mapping[str, float]
    guard: BudgetGuard
    updated_at: datetime
    five_hour: RateWindow | None = None
    seven_day: RateWindow | None = None
    rate_limited_until: datetime | None = None
    guard_reason: BudgetGuardReason | None = None
    # AD-13: each kept day's spend per Role, so a Story merging later can take its overhead share.
    history: Mapping[str, Mapping[str, float]] = field(default_factory=dict)

    def to_document(self) -> dict[str, Any]:
        """The whole file. `rate_limited_until` is written only while the guard waits for a reset."""
        document: dict[str, Any] = {
            "day": self.day,
            "budget_usd": self.budget_usd,
            "spent_usd": self.spent_usd,
            "by_role": dict(sorted(self.by_role.items())),
            "guard": str(self.guard),
            "guard_reason": str(self.guard_reason) if self.guard_reason is not None else None,
            "updated_at": _date(self.updated_at),
        }
        if self.history:
            document["history"] = {
                day: dict(sorted(by_role.items())) for day, by_role in sorted(self.history.items())
            }
        if self.five_hour is not None:
            document["five_hour"] = self.five_hour.to_document()
        if self.seven_day is not None:
            document["seven_day"] = self.seven_day.to_document()
        if self.rate_limited_until is not None:
            document["rate_limited_until"] = _date(self.rate_limited_until)
        return document

    @classmethod
    def from_document(cls, document: Any) -> Budget | None:
        """The budget, or None when the file is not one; a guard this build does not know is `normal`."""
        if not isinstance(document, Mapping):
            return None
        day = document.get("day")
        budget_usd = _number(document.get("budget_usd"))
        spent_usd = _number(document.get("spent_usd"))
        updated_at = _moment(document.get("updated_at"))
        if not isinstance(day, str) or budget_usd is None or spent_usd is None or updated_at is None:
            return None
        by_role = document.get("by_role")
        return cls(
            day=day,
            budget_usd=budget_usd,
            spent_usd=spent_usd,
            by_role={
                str(role): spent
                for role, spent in (by_role.items() if isinstance(by_role, Mapping) else ())
                if _number(spent) is not None
            },
            guard=_guard(document.get("guard")),
            guard_reason=_guard_reason(document.get("guard_reason")),
            updated_at=updated_at,
            five_hour=RateWindow.from_document(document.get("five_hour")),
            seven_day=RateWindow.from_document(document.get("seven_day")),
            rate_limited_until=_moment(document.get("rate_limited_until")),
            history=_history(document.get("history")),
        )

    def spend_share(self) -> float:
        """The share of the line spent, 0 to 1; a line of 0 is fully spent (`factory.toml` refuses one)."""
        if self.budget_usd <= 0:
            return 1.0
        return self.spent_usd / self.budget_usd


def _history(value: Any) -> dict[str, dict[str, float]]:
    """Each kept day's spend per Role; a day or a Role this build cannot read is dropped, never raised."""
    if not isinstance(value, Mapping):
        return {}
    history: dict[str, dict[str, float]] = {}
    for day, roles in value.items():
        if not isinstance(day, str) or not isinstance(roles, Mapping):
            continue
        kept = {
            str(role): float(spent)
            for role, spent in roles.items()
            if isinstance(role, str) and _number(spent) is not None
        }
        if kept:
            history[day] = kept
    return history


def _guard(value: Any) -> BudgetGuard:
    try:
        return BudgetGuard(value)
    except ValueError:
        return BudgetGuard.NORMAL


def _guard_reason(value: Any) -> BudgetGuardReason | None:
    try:
        return BudgetGuardReason(value)
    except ValueError:
        return None


def _number(value: Any) -> float | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return float(value)


def _moment(value: Any) -> datetime | None:
    if not isinstance(value, str):
        return None
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return None
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)


def _date(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
