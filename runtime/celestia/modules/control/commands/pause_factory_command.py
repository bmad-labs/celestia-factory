from dataclasses import dataclass

from celestia.shared.common.models.seedwork.command import Command


@dataclass(frozen=True)
class PauseFactoryCommand(Command):
    """Pause the Factory for a reason other than the User's own, such as a plan rate limit (AD-13).

    The `metering` module sends it; the `control` module writes `control.json` and notices every Agent.
    """

    scope: str
    reason: str
    notice: str
