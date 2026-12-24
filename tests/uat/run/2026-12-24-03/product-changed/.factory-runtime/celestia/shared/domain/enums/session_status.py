from enum import StrEnum


class SessionStatus(StrEnum):
    """`status` of a registry entry: `claude agents --json` values, plus the runner's own."""

    STARTING = "starting"
    IDLE = "idle"
    BUSY = "busy"
    WAITING = "waiting"
    BLOCKED = "blocked"
    DOWN = "down"
