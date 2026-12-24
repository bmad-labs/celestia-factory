from dataclasses import dataclass


@dataclass(frozen=True)
class SweepObligationsRequest:
    """The `loop` timer takes no field: it rings every overdue obligation (AD-26)."""
