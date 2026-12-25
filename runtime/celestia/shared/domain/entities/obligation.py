"""One open obligation and one action the sweep takes on it (AD-26, FR-17, FR-27)."""

from dataclasses import dataclass
from datetime import datetime

RERING = "rering"
HEALTH = "health"
ESCALATION = "escalation"
# The canon record kind; the health check that names the same row is `obligation-overdue`.
OBLIGATION_RECORD = "obligation.overdue"


@dataclass(frozen=True)
class Obligation:
    """One piece of open work the records name: its owner, its opening record and its deadline.

    `story_id` is set when the row is about one Story. `readable_at` is set when the owner could read the
    work only after it opened; the deadline then counts from there.
    """

    key: str
    owner: str
    opened_by: str
    opened_at: datetime
    deadline: datetime
    story_id: str | None = None
    settled_by: tuple[str, ...] = ()
    summary: str = ""
    item_kind: str | None = None
    readable_at: datetime | None = None

    @property
    def clock_start(self) -> datetime:
        return self.readable_at or self.opened_at


@dataclass(frozen=True)
class Action:
    """What the sweep does with one overdue obligation, and the deadline its record carries."""

    key: str
    kind: str
    attempt: int
    deadline: datetime
