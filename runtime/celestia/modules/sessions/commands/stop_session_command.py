from dataclasses import dataclass

from celestia.shared.common.models.seedwork.command import Command
from celestia.shared.domain.types.session_verdict import EndReason


@dataclass(frozen=True)
class StopSessionCommand(Command):
    """End one Agent's session through the shutdown order, keeping the Factory running (AD-1).

    A Lab destroy sends it for the Lab's App Validator. No registry entry means no session to stop, and
    nothing is recorded.
    """

    agent_id: str
    end_reason: EndReason = "stop"
