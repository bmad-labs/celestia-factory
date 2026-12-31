from dataclasses import dataclass

from celestia.shared.common.models.seedwork.command import Command


@dataclass(frozen=True)
class PublishWikiCommand(Command):
    """Publish `.factory/wiki/` to `factory_wiki_path` on `staging` (AD-4, D17).

    `reason` names why in the log: the `loop` gate saw a changed Wiki, or a publish left pending.
    """

    reason: str
