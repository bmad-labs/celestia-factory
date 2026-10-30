from dataclasses import dataclass


@dataclass(frozen=True)
class PublishResponse:
    """What a `publishing` use case did. `rejected` lists stray paths moved to `archive/rejected/`."""

    action: str
    commit: str | None = None
    pushed: bool = False
    rejected: tuple[str, ...] = ()
