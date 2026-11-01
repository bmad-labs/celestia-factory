from enum import StrEnum


class CompactionPhase(StrEnum):
    """Where one session's active compaction stands (D23).

    `normal` evaluates the triggers; each other value is one step the tick advances until the next report
    or the wait runs out.
    """

    NORMAL = "normal"
    CHECKPOINT_REQUESTED = "checkpoint-requested"
    COMPACT_SENT = "compact-sent"
    RESTORE_SENT = "restore-sent"
