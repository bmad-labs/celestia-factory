from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class ChangeExplanation:
    """What one PR changes, in words a reader needs no source code for (FR-20).

    `before` and `after` are short steps the runner draws as a picture. `changes` pairs each change with its
    reason. `watch_out` says what no test proved, when there is such a thing.
    """

    headline: str
    before: tuple[str, ...]
    after: tuple[str, ...]
    changes: tuple[tuple[str, str], ...]
    watch_out: str | None = None

    @classmethod
    def from_document(cls, document: Mapping[str, object]) -> ChangeExplanation:
        """The value of a checked `changeExplanation` document."""
        return cls(
            headline=document["headline"],
            before=tuple(document["before"]),
            after=tuple(document["after"]),
            changes=tuple((change["what"], change["why"]) for change in document["changes"]),
            watch_out=document.get("watch_out"),
        )

    def recorded(self) -> dict[str, object]:
        """The document as the verdict file holds it."""
        document: dict[str, object] = {
            "headline": self.headline,
            "before": list(self.before),
            "after": list(self.after),
            "changes": [{"what": what, "why": why} for what, why in self.changes],
        }
        if self.watch_out is not None:
            document["watch_out"] = self.watch_out
        return document

    def texts(self) -> tuple[str, ...]:
        """Every text of the explanation, for the checks of a text the User reads.

        Each one is checked alone: joined, a code fence left open in one would hide the texts after it.
        """
        pairs = [word for change in self.changes for word in change]
        return (self.headline, *self.before, *self.after, *pairs, self.watch_out or "")
