from dataclasses import dataclass


@dataclass(frozen=True)
class SchemaViolation:
    """Where a document breaks its schema: the key path from the root (empty at the root) and why."""

    path: tuple[str | int, ...]
    reason: str
