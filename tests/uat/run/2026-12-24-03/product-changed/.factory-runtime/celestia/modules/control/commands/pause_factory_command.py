from dataclasses import dataclass

from celestia.modules.control.usecases.pause_terms import NOTICE, REASON, SCOPE
from celestia.shared.common.models.seedwork.command import Command


@dataclass(frozen=True)
class PauseFactoryCommand(Command):
    """Pause the Factory for a reason other than the User's own, such as a plan rate limit (AD-13).

    The default is the User's own pause: a caller that names no reason writes the words `control.pause`
    writes. `replace_existing` lets a runner hand one of its pauses to another (a plan wait that ends
    as the login is lost); the User's own reason is never replaced.
    """

    scope: str = SCOPE
    reason: str = REASON
    notice: str = NOTICE
    replace_existing: bool = False
