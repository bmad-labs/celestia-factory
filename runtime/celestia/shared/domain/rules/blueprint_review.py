"""AD-16, FR-26, D34: the Operations Director's review of one Blueprint change at one PR SHA.

The command writes it, and the merge, both grades, the watch and the daily issue read it, so its path, its
words and its checks stand here once.
"""

import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from typing import Any

from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.protected_path import BLUEPRINT_BRANCH, repo_path_matches
from celestia.shared.domain.rules.user_message import one_line
from celestia.shared.domain.types.product_layout import ProductLayout

FITS = "fits"
CONFLICTS = "conflicts"
DIAGRAM_KINDS = (
    "flowchart",
    "graph",
    "sequenceDiagram",
    "stateDiagram-v2",
    "stateDiagram",
    "classDiagram",
    "erDiagram",
)
SHORT_SHA = 12
_FENCE = "```"
_FIRST_WORD = re.compile(r"\s*([\w-]*)")


@dataclass(frozen=True)
class BlueprintReview:
    """Whether a change fits the User's direction, what it changes in plain words, and its Mermaid source."""

    result: str
    before: str
    after: str
    why: str
    diagram: str
    conflicts_with: str | None = None

    @classmethod
    def from_document(cls, document: Mapping[str, Any]) -> BlueprintReview:
        return cls(
            document["result"],
            document["before"],
            document["after"],
            document["why"],
            document["diagram"],
            document.get("conflicts_with"),
        )

    def recorded(self) -> dict[str, object]:
        document: dict[str, object] = {"result": self.result}
        if self.conflicts_with is not None:
            document["conflicts_with"] = self.conflicts_with
        document.update(before=self.before, after=self.after, why=self.why, diagram=self.diagram)
        return document

    @property
    def conflicts(self) -> bool:
        return self.result == CONFLICTS

    @property
    def text(self) -> str:
        """The review as the User reads it, on the PR and in the issue of the day."""
        result = (
            f"**This change conflicts with your direction:** {one_line(self.conflicts_with or '')}"
            if self.conflicts
            else "**This change fits your direction.**"
        )
        return "\n\n".join(
            (
                result,
                f"**Before:** {one_line(self.before)}",
                f"**Now:** {one_line(self.after)}",
                f"**Why:** {one_line(self.why)}",
                f"{_FENCE}mermaid\n{self.diagram}\n{_FENCE}",
            )
        )


def review_path(pr: int, sha: str) -> str:
    """`.factory/blueprint-reviews/<pr>/<sha>.json`: the one Blueprint review of this PR SHA."""
    return f"blueprint-reviews/{pr}/{sha}.json"


def review_at(snapshots: SnapshotRepository, pr: int, sha: str) -> BlueprintReview | None:
    """The review of this PR SHA, or None: a review of an earlier head says nothing about this one."""
    document = snapshots.read(review_path(pr, sha))
    return BlueprintReview.from_document(document) if document is not None else None


def review_key(pr: int, sha: str) -> str:
    """The key in the marker of the PR comment, which a retry looks for (AD-16)."""
    return f"{review_key_prefix(pr)}{sha[:SHORT_SHA]}"


def review_key_prefix(pr: int) -> str:
    """The part of the key that every review of this PR has, whatever its head."""
    return f"blueprint-review:{pr}:"


def diagram_problem(diagram: str) -> str | None:
    """Why the runner refuses this Mermaid source, or None. It checks the form and draws nothing."""
    if _FENCE in diagram:
        return (
            "the diagram holds a code fence; send the Mermaid source alone, because the runner adds the fence"
        )
    if _FIRST_WORD.match(diagram)[1] not in DIAGRAM_KINDS:
        return f"the first line must name the kind of diagram, one of {', '.join(DIAGRAM_KINDS)}"
    return None


def changes_blueprint(branch: str, paths: Iterable[str], layout: ProductLayout) -> bool:
    """True when one path is a file of a Blueprint part.

    A Blueprint Change PR can hold the change proposal alone. It has a grade, so it needs a review too.
    """
    globs = tuple(glob for part in layout.blueprint_parts() for glob in part.globs)
    if branch.startswith(BLUEPRINT_BRANCH):
        globs = (*globs, layout.change_proposal)
    return any(repo_path_matches(path, globs) for path in paths)
