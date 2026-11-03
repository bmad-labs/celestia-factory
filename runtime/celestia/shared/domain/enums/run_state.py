from enum import StrEnum


class RunState(StrEnum):
    """A Story's run state: the keys of the canon Status transitions table (AD-11)."""

    CLAIMED = "claimed"
    BUILDING = "building"
    VALIDATING = "validating"
    REVIEWING = "reviewing"
    GRADING = "grading"
    PARKED = "parked"
    MERGING = "merging"
    MERGED = "merged"


# AD-20: a Story runs while its last state occupies its Lab; a parked or merged Story collides with nothing.
RUNNING_STATES = frozenset(RunState) - {RunState.PARKED, RunState.MERGED}
