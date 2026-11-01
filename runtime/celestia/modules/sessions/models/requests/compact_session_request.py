from dataclasses import dataclass


@dataclass(frozen=True)
class CompactSessionRequest:
    """The `tick` timer takes no field: one tick advances every registered session's compaction step."""
