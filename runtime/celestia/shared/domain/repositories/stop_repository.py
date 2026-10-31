from typing import Protocol

from celestia.shared.domain.entities.shutdown import Shutdown


class StopRepository(Protocol):
    """`registry/stop.json`: the stop in progress, so a tick and a restarted runner continue it."""

    def read(self) -> Shutdown | None:
        """The recorded stop, or None when no stop was ever asked for."""
        ...

    def save(self, shutdown: Shutdown) -> None:
        """Replace the whole record."""
        ...

    def clear(self) -> None:
        """Forget the stop: `control.start` begins a new run of the Factory."""
        ...
