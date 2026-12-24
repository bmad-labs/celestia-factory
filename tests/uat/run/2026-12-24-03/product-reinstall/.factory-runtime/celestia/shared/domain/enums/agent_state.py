from enum import StrEnum


class AgentState(StrEnum):
    """The plain words of one Agent's state in the `control.status` summary (FR-2)."""

    WORKING = "working"
    IDLE = "idle"
    BLOCKED = "blocked"
    HELD = "held"
    DOWN = "down"
