from dataclasses import dataclass


@dataclass(frozen=True)
class RefreshSessionsRequest:
    """The `tick` timer takes no field: it follows every registered session."""
