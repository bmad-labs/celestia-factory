from typing import Protocol

from celestia.shared.domain.entities.meter import MeterState


class MeterStateRepository(Protocol):
    """`registry/meter.json`: the runner's per-session baselines (AD-13).

    Runner-only state, beside `registry/sessions.json`, so the day's spend survives a runner restart.
    """

    def read(self) -> MeterState | None:
        """The state, or None when the file is missing or is not one."""
        ...

    def save(self, state: MeterState) -> None:
        """Replace the file atomically."""
        ...
