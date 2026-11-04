"""AD-21, FR-9: the one verdict of a PR SHA, its summary line and one comment per finding.

The review body holds the verdict and the finding count and nothing else, because the verdict is what the
Lab argues with and the file is the approval. A finding with a path and a line becomes one inline comment
on that line; a finding with no line becomes its own PR comment, prefixed with `path:line` when a demoted
inline comment loses its anchor. Every citation is checked before the call touches GitHub: a finding with
no citation names no rule the Lab can answer (FR-9).

A PR comment carries the canon marker of `04-egress-api/github.md:21`, whose key names this PR, the short
SHA, the Story and the finding: it is stable across retries with any `request_id`, so a retry finds the
comments the first call posted.
"""

import re
from collections.abc import Iterable
from dataclasses import dataclass

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.github_writes import agent_header, agent_marker

APPROVE = "approve"
SEND_BACK = "send-back"
APPROVE_LINE = "Approve."
SEND_BACK_LINE = "Send back: {count} {word}."
FINDING = "finding"
FINDINGS = "findings"
SHORT_SHA = 12
FENCE = "```"
_REVIEW_ID = re.compile(r"#pullrequestreview-(\d+)")


@dataclass(frozen=True)
class Finding:
    """One review finding as the Review Lead reports it: where, how bad, citing what, saying what."""

    severity: str
    cites: str
    text: str
    path: str | None = None
    line: int | None = None

    def recorded(self, number: int) -> dict[str, object]:
        """The finding as the verdict file holds it, numbered from 1 in report order."""
        document: dict[str, object] = {"n": number}
        if self.path is not None:
            document["path"] = self.path
        if self.line is not None:
            document["line"] = self.line
        document.update(severity=self.severity, cites=self.cites, text=self.text)
        return document


def verdict_path(pr: int, sha: str) -> str:
    """`.factory/reviews/<pr>/<sha>.json`: the one verdict file of this PR SHA (D5)."""
    return f"reviews/{pr}/{sha}.json"


def verdict_line(verdict: str, findings: int) -> str:
    """The review body's one line: `Approve.` or `Send back: 2 findings.`."""
    if verdict == APPROVE:
        return APPROVE_LINE
    word = FINDING if findings == 1 else FINDINGS
    return SEND_BACK_LINE.format(count=findings, word=word)


def summary_refusal(summary: str, verdict: str, findings: int) -> str | None:
    """The detail `CF101` names, or None when the caller's summary is the rendered line."""
    line = verdict_line(verdict, findings)
    if summary == line:
        return None
    return f"summary: this call's summary is `{line}`; send that line"


def citation_refusal(findings: Iterable[Finding]) -> str | None:
    """The detail `CF101` names for the first finding with no citation, or None when all cite one."""
    for number, finding in enumerate(findings, start=1):
        if not finding.cites.strip():
            return (
                f"cites: finding {number} names no citation; cite a Blueprint section, "
                "a Story criterion or a failed holdout id"
            )
    return None


def has_line(finding: Finding) -> bool:
    """True when the finding names a file and a line, so it becomes an inline comment."""
    return finding.path is not None and finding.line is not None


def inline_body(number: int, finding: Finding) -> str:
    """One finding's body: `<n>. [<severity>] <cites>: <text>` (FR-9)."""
    return f"{number}. [{finding.severity}] {finding.cites}: {finding.text}"


def comment_text(number: int, finding: Finding) -> str:
    """One finding's PR comment: the inline body, prefixed by its anchor when it had one.

    A demoted finding keeps `path:line`; a finding that only names a file keeps the path, so the comment
    still says what it is about; a finding about the PR as a whole is the body alone.
    """
    if finding.path is None:
        return inline_body(number, finding)
    if finding.line is None:
        return f"{finding.path}\n\n{inline_body(number, finding)}"
    return f"{finding.path}:{finding.line}\n\n{inline_body(number, finding)}"


def comment_key(story_id: str, pr: int, sha: str, number: int) -> str:
    """AD-16's `<kind>:<story-or-pr>:<sha-or-seq>`: this verdict, the Story, the PR and the short SHA."""
    return f"review.verdict:{story_id}:{pr}-{sha[:SHORT_SHA]}#{number}"


def comment_body(text: str, display_name: str, role: Role, agent_id: str, key: str) -> str:
    """One Agent PR comment: the display header, the finding's text, then the canon marker.

    A text that may hold an unclosed fence puts the marker first on its own line, so the marker is never
    swallowed by the fence; every other body keeps the canon order and ends with it.
    """
    marker = agent_marker(agent_id, key)
    tail = f"{marker}\n\n{text}" if FENCE in text else f"{text}\n\n{marker}"
    return f"{agent_header(display_name, role)}\n\n{tail}"


def review_id(review_url: str) -> int | None:
    """The id in `…/pull/42#pullrequestreview-1000`; None for a URL that names no review."""
    match = _REVIEW_ID.search(review_url)
    return int(match.group(1)) if match is not None else None
