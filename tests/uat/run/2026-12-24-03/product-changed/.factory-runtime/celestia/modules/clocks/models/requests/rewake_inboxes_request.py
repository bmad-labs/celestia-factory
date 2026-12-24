from dataclasses import dataclass


@dataclass(frozen=True)
class RewakeInboxesRequest:
    """The `tick` timer takes no field: it re-wakes every idle Agent whose wake was lost (D16)."""
