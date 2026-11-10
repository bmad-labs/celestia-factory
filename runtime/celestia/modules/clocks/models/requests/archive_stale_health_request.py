from dataclasses import dataclass


@dataclass(frozen=True)
class ArchiveStaleHealthRequest:
    """The `loop` timer takes no field: the use case decides from `registry/health.json` and its clock."""
