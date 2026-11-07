from typing import Protocol

from celestia.shared.domain.entities.epic_restart_ask import EpicRestartAsk


class EpicRestartRepository(Protocol):
    """`registry/epic-restart.json`: the Epic restarts the merges asked for and the runner still owes."""

    def read(self) -> tuple[EpicRestartAsk, ...]:
        """Every waiting ask; empty when the file was never written.

        A file that does not parse raises instead of answering empty: an empty answer would look like no
        ask, and the next hold would overwrite the asks this file may still hold.
        """
        ...

    def save(self, asks: tuple[EpicRestartAsk, ...]) -> None:
        """Replace the whole file; an empty tuple writes no pending ask."""
        ...
