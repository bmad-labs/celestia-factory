from dataclasses import dataclass


@dataclass(frozen=True)
class SumMetersRequest:
    """The `tick` timer takes no field: it sums every meter file it finds (AD-13)."""
