from dataclasses import dataclass

from celestia.shared.common.models.seedwork.command import Command


@dataclass(frozen=True)
class WakeAgentCommand(Command):
    """Ring one Agent so it reads its inbox; it carries no work (AD-12).

    `item` is the kind the sender just wrote, when it knows it: a paused Factory wakes for a `notice`
    only. No live session means nothing to wake.
    """

    agent_id: str
    item: str | None = None
