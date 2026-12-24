from dataclasses import dataclass


@dataclass(frozen=True)
class AdvanceStopRequest:
    """The `tick` timer takes no field: it advances the stop recorded in `registry/stop.json`."""
