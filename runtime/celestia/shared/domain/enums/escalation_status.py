from enum import StrEnum


class EscalationStatus(StrEnum):
    """The state of one Escalation, rebuilt from its records (`README.md` Escalation table, FR-17)."""

    OPEN = "open"
    ANSWERED = "answered"
    DEFAULT_USED = "default-used"
    CLOSED = "closed"
