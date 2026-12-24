from typing import Protocol

from celestia.shared.domain.types.smoke_report import SmokeReport


class SmokeTestApi(Protocol):
    """The upgrade smoke test of one pinned Claude Code (AD-22, R18).

    `run` starts the scratch sessions itself; `passed` answers from the evidence already on disk, so a
    start on a pin that passed once pays nothing.
    """

    def run(self, pin: str) -> SmokeReport:
        """Run every check in order in a scratch home and a scratch config folder, and stop at the first
        failure."""
        ...

    def passed(self, pin: str) -> bool:
        """True when the last smoke run of `pin` passed."""
        ...
