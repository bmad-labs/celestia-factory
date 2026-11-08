from typing import Protocol

from celestia.shared.domain.types.wiki_publish import WikiPublishState


class WikiPublishRepository(Protocol):
    """`registry/wiki-publish.json`: the Factory Wiki digest last published, runner-only.

    The digest is what keeps an unchanged Wiki from being published twice; the pending entry is what lets
    the next trigger finish a publish that a crash cut in half. A reader sees the old state or the new one.
    """

    def read(self) -> WikiPublishState:
        """The saved state; an absent or unreadable file answers an empty state."""
        ...

    def save(self, state: WikiPublishState) -> None:
        """Replace the state whole."""
        ...
