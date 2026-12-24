"""D32: the daily issue that lists every change merged without the User, and its `change-issues.json` rows."""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Any

from celestia.shared.domain.rules.github_writes import agent_marker
from celestia.shared.domain.rules.inbox import RUNNER
from celestia.shared.domain.rules.user_message import table

CHANGE_ISSUES = "change-issues.json"
TITLE = "Blueprint Changed — {date}"
# Each open issue costs two GitHub reads on every loop, so an issue nobody closes must leave the watch.
WATCH_DAYS = 7


@dataclass(frozen=True)
class Change:
    """One merged pull request, in the words the Operations Director wrote for the User."""

    pr: int
    change: str
    reason: str
    merged_at: str


@dataclass(frozen=True)
class ChangeIssue:
    """The changes of one day; `issue` is None until GitHub has it, `posted` counts the rows it shows."""

    date: str
    changes: tuple[Change, ...]
    seen_until: datetime
    issue: int | None = None
    posted: int = 0

    @property
    def key(self) -> str:
        """Names the first PR too: a second issue on one day, after the User closed the first, is another.

        The number stands before the date: the lookup reads a part of the text, so `:10` would find `:100`.
        """
        return f"change-issue:{self.changes[0].pr}:{self.date}"

    @property
    def title(self) -> str:
        return TITLE.format(date=self.date)

    @property
    def body(self) -> str:
        count = len(self.changes)
        merged = "1 change" if count == 1 else f"{count} changes"
        rows = [(entry.change, entry.reason, f"#{entry.pr}") for entry in self.changes]
        intro = (
            f"The Factory merged {merged} to itself or to the design on this day. You approved none of them, "
            "so please read this list."
        )
        undo = (
            f"**To undo a change**, write a comment here, for example `undo #{self.changes[0].pr}`. The "
            "Operations Director reads it and takes the change back."
        )
        close = (
            f"**When all is good**, close this issue. The Factory reads comments here for {WATCH_DAYS} days."
        )
        listed = table(("What changed", "Why", "Pull request"), rows)
        return "\n\n".join((intro, listed, undo, close, agent_marker(RUNNER, self.key)))

    @property
    def is_posted(self) -> bool:
        return self.issue is not None and self.posted >= len(self.changes)

    def is_old(self, now: datetime) -> bool:
        return now.astimezone().date() - datetime.fromisoformat(self.date).date() > timedelta(days=WATCH_DAYS)

    def after_close(self) -> ChangeIssue | None:
        """The rows a closed issue never showed, for a new issue; None when it showed them all."""
        left = self.changes[self.posted :]
        return ChangeIssue(self.date, left, self.seen_until) if left else None


def time_text(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def issues_from(document: Mapping[str, Any] | None) -> tuple[ChangeIssue, ...]:
    return tuple(_issue_from(entry) for entry in (document or {}).get("issues", ()))


def issues_document(issues: Sequence[ChangeIssue]) -> dict[str, Any]:
    return {"issues": [_issue_document(issue) for issue in issues]}


def with_change(issues: Sequence[ChangeIssue], change: Change, now: datetime) -> tuple[ChangeIssue, ...]:
    """The issues with one more row, on the local day of `now`; a PR that has a row gets no second one."""
    if any(entry.pr == change.pr for issue in issues for entry in issue.changes):
        return tuple(issues)
    date = now.astimezone().date().isoformat()
    if not any(issue.date == date for issue in issues):
        return (*issues, ChangeIssue(date, (change,), now))
    return tuple(
        replace(issue, changes=(*issue.changes, change)) if issue.date == date else issue for issue in issues
    )


def _issue_from(entry: Mapping[str, Any]) -> ChangeIssue:
    return ChangeIssue(
        entry["date"],
        tuple(
            Change(change["pr"], change["change"], change["reason"], change["merged_at"])
            for change in entry["changes"]
        ),
        datetime.fromisoformat(entry["seen_until"]),
        entry.get("issue"),
        entry["posted"],
    )


def _issue_document(issue: ChangeIssue) -> dict[str, Any]:
    document: dict[str, Any] = {"date": issue.date}
    if issue.issue is not None:
        document["issue"] = issue.issue
    document["seen_until"] = time_text(issue.seen_until)
    document["posted"] = issue.posted
    document["changes"] = [
        {"pr": entry.pr, "change": entry.change, "reason": entry.reason, "merged_at": entry.merged_at}
        for entry in issue.changes
    ]
    return document
