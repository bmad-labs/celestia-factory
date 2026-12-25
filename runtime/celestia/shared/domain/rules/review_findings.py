"""FR-10, AD-16: which review findings of a PR are still open, read from GitHub.

GitHub holds the state. A finding on a code line is an inline thread that the Factory App started, because
only a verdict starts one. A finding with no line is a comment of the App at PR level whose marker carries the
verdict's key. A thread or a comment of the User is never a finding: it has its own path (D21). A person who
resolves a finding by hand settles it: GitHub's state counts, whoever set it.
"""

import re
from collections.abc import Iterable, Sequence
from dataclasses import dataclass

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.github_writes import pr_owner
from celestia.shared.domain.types.github_objects import IssueComment, ReviewThread

_HEADER = re.compile(r"\A\*\*\[[^\]\n]*\]\*\*\s*")
# A comment's own marker ends its body, or stands right after the header when the text holds a code fence. A
# marker anywhere else is quoted text.
_FINDING = rf"<!-- factory-agent={Role.REVIEW_LEAD}; key=review\.verdict:[^;\s]+ -->"
_FINDING_MARKER = re.compile(rf"{_HEADER.pattern}{_FINDING}|{_FINDING}\s*\Z")
_REPLY_MARKER = re.compile(r"<!-- factory-agent=[^>]* -->\s*\Z")
_MARKER = re.compile(rf"<!-- factory-agent={Role.REVIEW_LEAD}; key=review\.verdict:[^;\s]+ -->\s*\Z")
_HEADER = re.compile(r"\A\*\*\[[^\]\n]*\]\*\*\s*")
_MARKER = re.compile(r"\s*<!-- factory-agent=[^>]* -->\s*")


@dataclass(frozen=True)
class ReviewFinding:
    """One finding as GitHub shows it now: its comment, whether it is settled, and who wrote last."""

    comment_id: int
    url: str
    text: str
    last_writer: str
    node_id: str
    inline: bool
    settled: bool


def review_findings(threads: Sequence[ReviewThread], bot_login: str) -> tuple[ReviewFinding, ...]:
    """Every finding of the PR, settled or not, in GitHub's order."""
    found = []
    for thread in threads:
        first = thread.first
        if first.author != bot_login or not _is_finding(thread):
            continue
        last = thread.last if thread.inline else _last_answer(first, threads)
        writer = Role.REVIEW_LEAD.value if last.id == first.id else _writer(last, bot_login)
        text = _MARKER.sub("\n\n", _HEADER.sub("", first.body)).strip()
        found.append(
            ReviewFinding(first.id, first.url, text, writer, thread.node_id, thread.inline, thread.settled)
        )
    return tuple(found)


def open_finding_refusal(threads: Sequence[ReviewThread], bot_login: str, pr: int) -> str | None:
    """The detail `CF415` names for the first open finding, or None when every finding is settled."""
    waiting = [finding for finding in review_findings(threads, bot_login) if not finding.settled]
    if not waiting:
        return None
    first = waiting[0]
    return (
        f"PR {pr} has {len(waiting)} open review comment(s): {', '.join(str(f.comment_id) for f in waiting)}. "
        f"In {first.url} the last word is from {first.last_writer}. The Agent that owns the PR answers each one, "
        "and the Review Lead settles it with `celestia comment` `resolves`"
    )


def pr_level_url(threads: Iterable[ReviewThread], comment_id: int) -> str | None:
    """The link of a comment at PR level, or None when the id is no such comment."""
    return next((t.first.url for t in threads if not t.inline and t.first.id == comment_id), None)


def answer_text(url: str, text: str) -> str:
    """An answer to a comment at PR level: GitHub has no thread there, so the link says what it answers."""
    return f"Answer to [this comment]({url}):\n\n{text}"


def _is_finding(thread: ReviewThread) -> bool:
    """Whether the App's first comment is a finding.

    An inline finding ends with no marker and every reply of an Agent does, so a thread whose first comment was
    deleted does not turn a reply into a finding.
    """
    if thread.inline:
        return _REPLY_MARKER.search(thread.first.body) is None
    return _FINDING_MARKER.search(thread.first.body) is not None


def _writer(comment: IssueComment, bot_login: str) -> str:
    """The fixed id of the Agent that wrote the comment through the App, else the GitHub login."""
    owner = pr_owner(comment.body) if comment.author == bot_login else None
    return owner if owner is not None else comment.author


def _last_answer(finding: IssueComment, threads: Iterable[ReviewThread]) -> IssueComment:
    """The newest comment at PR level that links the finding, or the finding when nobody answered."""
    link = re.compile(rf"{re.escape(finding.url)}(?!\d)")
    answers = [
        t.first for t in threads if not t.inline and t.first.id != finding.id and link.search(t.first.body)
    ]
    return max(answers, key=lambda comment: comment.created_at, default=finding)
