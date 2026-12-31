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
    """`registry/wiki-publish.json`: the digest last published, and the publish a crash left open.

    `day` is the local day of the newest publish PR, set when it is found or opened and again at its merge:
    at most one publish PR opens a day (AD-4).
    """

    digest: str | None = None
    pending: WikiPublishPending | None = None
    day: str | None = None
