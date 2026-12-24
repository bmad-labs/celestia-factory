from dataclasses import dataclass


@dataclass(frozen=True)
class WatchPowerRequest:
    """The `loop` timer takes no field: it reads the power source and the Factory state each run."""
