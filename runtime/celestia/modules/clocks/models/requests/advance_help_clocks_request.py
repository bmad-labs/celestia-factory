from dataclasses import dataclass


@dataclass(frozen=True)
class AdvanceHelpClocksRequest:
    """The `loop` timer takes no field: it moves every Help Request whose step ran out (FR-34)."""
