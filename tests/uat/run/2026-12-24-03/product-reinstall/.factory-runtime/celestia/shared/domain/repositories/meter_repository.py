from typing import Protocol

from celestia.shared.domain.entities.meter import MeterReading


class MeterRepository(Protocol):
    """`~/.celestia/<repo>/meter/`: one reading file per session (AD-13).

    The status line app writes; the runner reads every file each tick.
    """

    def readings(self) -> list[MeterReading]:
        """Every reading on disk; a file that is not a reading is skipped, never raised."""
        ...

    def save(self, reading: MeterReading) -> None:
        """Replace this session's file atomically: a reader sees the old or the new reading."""
        ...
