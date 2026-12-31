"""D32: the daily issue that lists every change merged without the User or changed the Blueprint, and its rows."""

from collections import Counter
from collections.abc import Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime, timedelta
from typing import Any

from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.blueprint_review import BlueprintReview
from celestia.shared.domain.rules.github_writes import agent_marker
from celestia.shared.domain.rules.inbox import RUNNER
from celestia.shared.domain.rules.user_message import table

CHANGE_ISSUES = "change-issues.json"
TITLE = "Blueprint Changed — {date}"
# Each open issue costs two GitHub reads on every loop, so an issue nobody closes must leave the watch.
WATCH_DAYS = 7
# GitHub refuses a body over 65536 characters. The rest is room for characters it counts as more than one.
BODY_LIMIT = 60_000
NO_REVIEW = "No Blueprint review exists for the merged version."


@dataclass(frozen=True)
class Change:
    """One change of a merged pull request, in words for the User.

    A pull request with several changes has one entry for each. `review` is the Blueprint review at the
    merged head; only the first entry of a pull request holds it, so the issue draws one picture.
    """

    pr: int
    change: str
    reason: str
    merged_at: str
    review: BlueprintReview | None = None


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
        intro = (
            "These changes to the Factory or to the Blueprint merged on this day. The Factory merges some of "
            "them without you, so please read this list."
        )
        undo = (
            f"**To undo a change**, write a comment here, for example `undo {self._undo_example()}`. The "
            "Operations Director reads it and takes the change back."
        )
        close = (
            f"**When all is good**, close this issue. The Factory reads comments here for {WATCH_DAYS} days."
        )
        ending = (undo, close, agent_marker(RUNNER, self.key))
        listed = self._table(BODY_LIMIT - len("\n\n".join((intro, "", *ending))))
        room = BODY_LIMIT - len("\n\n".join((intro, listed, *ending)))
        return "\n\n".join((intro, listed, *self._pictures(room), *ending))

    def _table(self, room: int) -> str:
        """Every row; when they do not fit in `room` characters, What and Why are clipped to one share."""
        cells = self._pull_cells()

        def listed(share: int | None) -> str:
            rows = [
                (_clipped(entry.change, share), _clipped(entry.reason, share), cell)
                for entry, cell in zip(self.changes, cells, strict=True)
            ]
            return table(("What changed", "Why", "Pull request"), rows)

        text = listed(None)
        if len(text) <= room:
            return text
        texts = 2 * len(self.changes)
        share = max(1, (room - len(listed(0))) // texts)
        # A cell grows when it is written (`|` becomes `&#124;`), so the share shrinks until the rows fit.
        while len(text := listed(share)) > room and share > 1:
            share = max(1, share - max(1, (len(text) - room) // texts))
        return text

    def _pull_cells(self) -> list[str]:
        """`#12`, or `#12 (change 2)` when the pull request has several rows: the User names one to undo it."""
        total = Counter(entry.pr for entry in self.changes)
        seen: Counter[int] = Counter()
        cells = []
        for entry in self.changes:
            seen[entry.pr] += 1
            number = f" (change {seen[entry.pr]})" if total[entry.pr] > 1 else ""
            cells.append(f"#{entry.pr}{number}")
        return cells

    def _undo_example(self) -> str:
        total = Counter(entry.pr for entry in self.changes)
        several = next((pr for pr, count in total.items() if count > 1), None)
        return f"#{self.changes[0].pr}" if several is None else f"#{several} change 2"

    def _pictures(self, room: int) -> list[str]:
        """One open block per reviewed change; the ones that do not fit in `room` characters are named."""
        shown: list[str] = []
        left_out: list[str] = []
        for entry in self.changes:
            if entry.review is None:
                continue
            block = f"<details open>\n<summary>#{entry.pr}: summary and picture</summary>\n\n{entry.review.text}\n\n</details>"
            if len(block) > room:
                left_out.append(f"#{entry.pr}")
                continue
            shown.append(block)
            room -= len(block)
        if left_out:
            shown.append(
                f"There is no room here for more pictures. A comment on each pull request holds its own: {', '.join(left_out)}."
            )
        return shown

    @property
    def is_posted(self) -> bool:
        return self.issue is not None and self.posted >= len(self.changes)

    def is_old(self, now: datetime) -> bool:
        return now.astimezone().date() - datetime.fromisoformat(self.date).date() > timedelta(days=WATCH_DAYS)

    def after_close(self) -> ChangeIssue | None:
        """The rows a closed issue never showed, for a new issue; None when it showed them all."""
        left = self.changes[self.posted :]
        return ChangeIssue(self.date, left, self.seen_until) if left else None


def _clipped(text: str, share: int | None) -> str:
    if share is None or len(text) <= share:
        return text
    return f"{text[: share - 1].rstrip()}…" if share else ""


def time_text(moment: datetime) -> str:
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def issues_from(document: Mapping[str, Any] | None) -> tuple[ChangeIssue, ...]:
    return tuple(_issue_from(entry) for entry in (document or {}).get("issues", ()))


def issues_document(issues: Sequence[ChangeIssue]) -> dict[str, Any]:
    return {"issues": [_issue_document(issue) for issue in issues]}


def with_changes(
    issues: Sequence[ChangeIssue], changes: Sequence[Change], now: datetime
) -> tuple[ChangeIssue, ...]:
    """The issues with the rows of one merged PR, on the local day of `now`.

    A PR that has rows gets no more: the merge and the watch can both report it.
    """
    pr = changes[0].pr
    if any(entry.pr == pr for issue in issues for entry in issue.changes):
        return tuple(issues)
    date = now.astimezone().date().isoformat()
    if not any(issue.date == date for issue in issues):
        return (*issues, ChangeIssue(date, tuple(changes), now))
    return tuple(
        replace(issue, changes=(*issue.changes, *changes)) if issue.date == date else issue
        for issue in issues
    )


def add_changes(snapshots: SnapshotRepository, changes: Sequence[Change], moment: datetime) -> None:
    """Keep the rows for the issue of the day of `moment`; `ReportChangesUseCase` posts them on the next loop."""
    issues = issues_from(snapshots.read(CHANGE_ISSUES))
    updated = with_changes(issues, changes, moment)
    if updated != issues:
        snapshots.replace(CHANGE_ISSUES, issues_document(updated))


def merged_change(pr: int, title: str, merged_at: str, review: BlueprintReview | None) -> Change:
    """The row of a Blueprint Change PR that merged with no row: the words of its review, else its title."""
    if review is None:
        return Change(pr, title, NO_REVIEW, merged_at)
    return Change(pr, review.after, review.why, merged_at, review)


def _issue_from(entry: Mapping[str, Any]) -> ChangeIssue:
    return ChangeIssue(
        entry["date"],
        tuple(
            Change(
                change["pr"],
                change["change"],
                change["reason"],
                change["merged_at"],
                BlueprintReview.from_document(change["review"]) if "review" in change else None,
            )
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
    document["changes"] = [_change_document(entry) for entry in issue.changes]
    return document


def _change_document(entry: Change) -> dict[str, Any]:
    document: dict[str, Any] = {
        "pr": entry.pr,
        "change": entry.change,
        "reason": entry.reason,
        "merged_at": entry.merged_at,
    }
    if entry.review is not None:
        document["review"] = entry.review.recorded()
    return document
