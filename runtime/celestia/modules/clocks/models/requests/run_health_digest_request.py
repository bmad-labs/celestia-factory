from dataclasses import dataclass


@dataclass(frozen=True)
class RunHealthDigestRequest:
    """The `loop` timer takes no field: the digest decides from the newest `health.digest` record (FR-27)."""
