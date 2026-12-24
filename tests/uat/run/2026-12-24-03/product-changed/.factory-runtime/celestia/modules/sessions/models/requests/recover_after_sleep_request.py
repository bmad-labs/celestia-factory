from dataclasses import dataclass


@dataclass(frozen=True)
class RecoverAfterSleepRequest:
    """The `tick` timer takes no field: it compares the two clocks with the ones of the last tick."""
