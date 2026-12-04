"""FR-22: a lesson links what taught it: a Decision Record, an issue the User filed, or a merged PR.

This rule reads the links out of a text; the use case resolves each one (the record store, GitHub) and
decides whether it is evidence.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from celestia.shared.domain.rules.review_packet import newest_checks
from celestia.shared.domain.types.github_objects import CheckRun
from celestia.shared.domain.types.github_repo import GitHubRepo

DECISION = "decision"
ISSUE = "issue"
PULL = "pull"
# GitHub's conclusions that let a PR merge: a skipped or neutral run is not a failure.
PASSING = ("success", "skipped", "neutral")
_UUID7 = re.compile(
    r"(?<![0-9a-f])[0-9a-f]{8}-[0-9a-f]{4}-7[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}(?![0-9a-f])"
)
_OBJECT_URL = re.compile(
    r"https://github\.com/(?P<owner>[^/\s]+)/(?P<name>[^/\s?#]+)/(?P<kind>issues|pull)/(?P<number>\d+)"
)


@dataclass(frozen=True)
class EvidenceLink:
    """One link a lesson may stand on: a Decision Record id, an issue or a PR of the product repo."""

    kind: str
    text: str
    number: int | None = None


def evidence_links(text: str, repo: GitHubRepo) -> tuple[EvidenceLink, ...]:
    """The links of `text` that can be evidence, in the order they appear.

    A URL of another repo is left out: the runner reads only its own product repo, so it cannot check
    that link, and a lesson may stand only on evidence the Factory can see.
    """
    found: list[tuple[int, EvidenceLink]] = []
    for match in _OBJECT_URL.finditer(text):
        if (match["owner"], match["name"]) != (repo.owner, repo.name):
            continue
        kind = ISSUE if match["kind"] == "issues" else PULL
        found.append((match.start(), EvidenceLink(kind, match.group(0), int(match["number"]))))
    found += [(match.start(), EvidenceLink(DECISION, match.group(0))) for match in _UUID7.finditer(text)]
    return tuple(link for _, link in sorted(found, key=lambda pair: pair[0]))


def all_checks_passed(runs: Iterable[CheckRun]) -> bool:
    """True when the PR ran at least one check and every check finished and passed.

    Only the newest attempt of each check name counts, so a superseded red run does not fail the evidence.
    """
    checked = newest_checks(runs)
    return bool(checked) and all(run.status == "completed" and run.conclusion in PASSING for run in checked)
