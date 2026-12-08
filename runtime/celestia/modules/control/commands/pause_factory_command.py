from dataclasses import dataclass

from celestia.modules.control.usecases.pause_terms import NOTICE, REASON, SCOPE
from celestia.shared.common.models.seedwork.command import Command


@dataclass(frozen=True)
class PauseFactoryCommand(Command):
    """Pause the Factory for a reason other than the User's own, such as a plan rate limit (AD-13).

    The default is the User's own pause: a caller that names no reason writes the words `control.pause`
    writes. The `metering` module sends it; the `control` module writes `control.json` and notices every
    Agent.
    """

    scope: str = SCOPE
    reason: str = REASON
    notice: str = NOTICE
