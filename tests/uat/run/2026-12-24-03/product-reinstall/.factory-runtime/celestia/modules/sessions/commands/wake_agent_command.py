from dataclasses import dataclass

from celestia.shared.common.models.seedwork.command import Command


@dataclass(frozen=True)
class WakeAgentCommand(Command):
    """Ring one Agent so it reads its inbox, or so it sees one line of a compaction step (AD-12, D23).

    `item` is the kind the sender just wrote, when it knows it: a paused Factory wakes for a `notice`
    only. `message` is the body of a line the sender owns (the checkpoint doorbell, the restore message):
    the handler puts the wake id in front, sends it through the same rungs, and the caller decides when to
    repeat it. No live session means nothing to wake.
    """

    agent_id: str
    item: str | None = None
    message: str | None = None
