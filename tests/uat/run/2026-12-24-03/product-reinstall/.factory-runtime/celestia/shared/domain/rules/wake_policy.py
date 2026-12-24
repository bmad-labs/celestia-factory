"""AD-12: a paused Factory wakes an Agent only for a notice, never for work."""

from collections.abc import Iterable

NOTICE = "notice"


def may_wake(paused: bool, item_kinds: Iterable[str]) -> bool:
    """True when a wake may ring: always while running, and while paused only for a `notice`."""
    if not paused:
        return True
    return NOTICE in item_kinds
