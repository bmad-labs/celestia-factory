from dataclasses import dataclass


@dataclass(frozen=True)
class LintWikisRequest:
    """The `loop` entry: every Wiki, once a local day (FR-22)."""
