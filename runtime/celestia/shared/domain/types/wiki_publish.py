from dataclasses import dataclass


@dataclass(frozen=True)
class WikiPublishPending:
    """A publish that was cut and not finished: its day, the digest it copied, and its outside key.

    `digest` is the content the cut copied, not the content at the next trigger: the Operations Director
    may write a page while a publish waits, and the digest recorded on the finish is the published one.
    """

    day: str
    digest: str
    key: str


@dataclass(frozen=True)
class WikiPublishState:
    """`registry/wiki-publish.json`: the digest last published, and the publish a crash left open."""

    digest: str | None = None
    pending: WikiPublishPending | None = None
