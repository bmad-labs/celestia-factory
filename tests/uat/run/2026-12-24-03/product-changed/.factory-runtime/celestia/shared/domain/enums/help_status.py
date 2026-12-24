from enum import StrEnum


class HelpStatus(StrEnum):
    """The state of one Help Request, read from its records (D8)."""

    OPEN = "open"
    ANSWERED = "answered"
    MOVED_UP = "moved-up"
