from dataclasses import dataclass


@dataclass(frozen=True)
class ApplyEscalationDeadlinesRequest:
    """The `loop` timer takes no field: it applies every safe default whose deadline passed (FR-17)."""
