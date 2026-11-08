import logging

from celestia.modules.publishing.commands.publish_wiki_command import PublishWikiCommand
from celestia.modules.publishing.models.responses.publish_response import PublishResponse
from celestia.modules.publishing.usecases.wiki_pages import factory_wiki_pages
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.repositories.wiki_publish_repository import WikiPublishRepository
from celestia.shared.domain.repositories.wiki_repository import WikiRepository
from celestia.shared.domain.rules.wiki_publish import wiki_digest

logger = logging.getLogger(__name__)


class PublishWikiUseCase:
    """`loop`: ask `publishing` for a Wiki publish only when `.factory/wiki/` changed (AD-4, D17).

    The gate is the digest in `registry/wiki-publish.json`: the last published content, and a publish a
    crash left pending. It runs before `knowledge.daily-review` on the same tick, so the day's report sees
    what the Wiki holds now, and it runs again after a merged Retro PR (that merge sends the command
    itself). An unchanged Wiki writes nothing at all.
    """

    def __init__(
        self,
        wiki: WikiRepository,
        states: WikiPublishRepository,
        bus: CommandBus,
    ) -> None:
        self._wiki = wiki
        self._states = states
        self._bus = bus

    def execute(self) -> PublishResponse:
        state = self._states.read()
        if state.pending is not None:
            self._bus.execute(PublishWikiCommand("pending"))
            return PublishResponse("wiki-published")
        if wiki_digest(factory_wiki_pages(self._wiki)) == state.digest:
            return PublishResponse("wiki-current")
        logger.info("the Factory Wiki changed since the last publish; publishing it")
        self._bus.execute(PublishWikiCommand("changed"))
        return PublishResponse("wiki-published")
