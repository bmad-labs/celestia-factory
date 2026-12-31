"""What the GitHub watch reads and what one User comment raises (D21, FR-18).

No webhook reaches the Mac, so the runner polls the open Escalations every loop. The cursor is the time of
the last User comment it reported, per issue or PR number: a loop that dies between its read and its write finds
the same cursor next time, re-reads those comments, and the item's request id keeps the second pass from
writing a second item.
"""

import re
from collections.abc import Iterable, Mapping, Sequence
from datetime import UTC, datetime
from typing import Any

from celestia.shared.domain.entities.escalation import Escalation
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.snapshot_repository import SnapshotRepository
from celestia.shared.domain.rules.escalation import reply_target
from celestia.shared.domain.rules.inbox import ITEM, RUNNER, SUMMARY_LIMIT, summary
from celestia.shared.domain.types.github_objects import IssueComment, PullReview, UserIssue

# `.factory/` names, as `06-data-modeling/` writes them.
WATCH = "github-watch.json"
USER_REPLY = "user-reply"
USER_REVIEW = "user-review"
USER_ISSUE = "user-issue"
# Every Agent body ends with this hidden marker (AD-16), so an issue that carries it is the Factory's own.
FACTORY_MARKER = "<!-- factory-agent="
# The body head the DM's item carries: enough for the PO to write the Story, inside the 200-character cap.
ISSUE_EXCERPT_LIMIT = 140
# The separator between the hint and the excerpt, and the excerpt the summary keeps when the title is long.
ISSUE_SEPARATOR = " — "
ISSUE_EXCERPT_MIN = 20
REPLY_HINT = "The User replied on Escalation issue {issue}. Read the comment, then record the decision."
PR_REPLY_HINT = "The User replied on PR #{pr}. Read the comment, then record the decision."
PR_REVIEW_HINT = (
    "The User's review {review} on PR #{pr} is {state}. Read that review, then record the decision."
)
ISSUE_HINT = "The User filed issue #{number}: {title}. Read it, then ask the PO for a fix Story."
# `P_INBOX_ITEM.text.maxLength`: the User's own words, cut as late as the record takes them (CAP-11).
WORDS_LIMIT = 4000
# The marker a cut body ends with, inside the cap, so the Agent knows the words are partial (J5).
CUT_MARKER = "…"
# A Plan PR is the PO's: its comment answers a question only the PO asked (AD-16, FR-5).
PLAN_REPLY_HINT = "The User replied on Plan PR #{pr}. Read the comment, then record the decision."
# A waiting Silver PR is the DM's: the User's review or comment is the answer the grade asked for (FR-33).
REVIEW_HINT = "The User's review {review} on PR #{pr} is {state}. Read that review, then record the decision."
SILVER_COMMENT_HINT = "The User commented on PR #{pr}. Read the comment, then record the decision."
# The User's words from before the newest question of the Agent: an old "1" approves no newer version.
EARLY_HINT = (
    'Older than the question "{question}"{version}, so no answer to it: the User\'s words on PR #{pr}. '
    "They can answer an earlier question. Read them."
)
EARLY_REVIEW_HINT = (
    'Older than the question "{question}"{version}, so no answer to it: '
    "the User's review {review} on PR #{pr} is {state}."
)
QUESTION_LIMIT = 45
SHORT_SHA = 7
PO = "po"
DM = "delivery-manager"
# `_common.schema.json#/$defs/sha`: a commit id the `main` cursor accepts.
_SHA = re.compile(r"^[0-9a-f]{40}$")


def cursor(document: Mapping[str, Any] | None) -> dict[int, datetime]:
    """The last User comment time read, per open Escalation; a document that does not read is empty."""
    return _comments_read(document, "escalations", "issue")


def plan_cursor(document: Mapping[str, Any] | None) -> dict[int, datetime]:
    """The last User comment time read, per open Plan PR; a closed PR is dropped from this list."""
    return _comments_read(document, "plan_prs", "pr")


def blueprint_prs(document: Mapping[str, Any] | None) -> set[int]:
    """The Blueprint Change PRs the last loop saw open; a file of an older release holds none."""
    return set((document or {}).get("blueprint_prs", ()))


def silver_cursor(document: Mapping[str, Any] | None) -> dict[int, datetime]:
    """The last User message time read, per Silver PR that waits; a PR that left `parked` is dropped."""
    return _comments_read(document, "silver_prs", "pr")


def _comments_read(document: Mapping[str, Any] | None, name: str, number: str) -> dict[int, datetime]:
    entries = document.get(name) if document is not None else None
    if not isinstance(entries, list):
        return {}
    seen: dict[int, datetime] = {}
    for entry in entries:
        if not isinstance(entry, Mapping):
            continue
        subject = entry.get(number)
        moment = _moment(entry.get("seen_until"))
        if isinstance(subject, int) and not isinstance(subject, bool) and moment is not None:
            seen[subject] = moment
    return seen


def issues_since(document: Mapping[str, Any] | None, now: datetime) -> datetime:
    """The time new User issues are read from; the first watch of a Factory starts it at `now`."""
    moment = _moment(document.get("issues_since")) if document is not None else None
    return moment or now


def watch_document(
    seen: Mapping[int, datetime],
    silver: Mapping[int, datetime],
    plans: Mapping[int, datetime],
    blueprints: Iterable[int],
    issues_since: datetime,
    main_sha: str,
    now: datetime,
) -> dict[str, Any]:
    """`github-watch.json` as `06-data-modeling` shapes it: the issues, `main`, the Escalations, the PRs."""
    return {
        "issues_since": _text(issues_since),
        "main_sha": main_sha,
        "escalations": [
            {"issue": issue, "seen_until": _text(moment)} for issue, moment in sorted(seen.items())
        ],
        "silver_prs": [{"pr": pr, "seen_until": _text(moment)} for pr, moment in sorted(silver.items())],
        "plan_prs": [{"pr": pr, "seen_until": _text(moment)} for pr, moment in sorted(plans.items())],
        "blueprint_prs": sorted(blueprints),
        "updated_at": _text(now),
    }


def main_cursor(document: Mapping[str, Any] | None) -> str | None:
    """The `main` head the last loop stored, or None when the document holds none this schema accepts."""
    value = document.get("main_sha") if document is not None else None
    if not isinstance(value, str) or not _SHA.match(value):
        return None
    # Git writes an all-zero id where there is no commit; it names no head.
    return None if not value.strip("0") else value


def main_moved(document: Mapping[str, Any] | None, head: str) -> bool:
    """True when `head` is not the `main` cursor the document holds; a document with no cursor reads as moved."""
    return main_cursor(document) != head


def watch_snapshot(snapshots: SnapshotRepository) -> Mapping[str, Any] | None:
    """`github-watch.json` when it reads as one document; a torn file or another shape reads as no cursor.

    A torn file raises `ValueError` from the JSON read and a JSON array is not a document. Neither is a
    `FactoryError`, so a reader that let them through would stop the loop every tick and never rewrite
    the cursor.
    """
    try:
        document = snapshots.read(WATCH)
    except ValueError:
        return None
    return document if isinstance(document, Mapping) else None


def new_comments(
    comments: Sequence[IssueComment], login: str, since: datetime | None
) -> tuple[IssueComment, ...]:
    """The comments the User wrote that this watch has not read yet, oldest first.

    GitHub times are whole seconds, so a comment may share the second of the cursor: it counts as new,
    and the request id of its item keeps the second read from writing it again. `since` is None for an
    issue no cursor names yet, whose every comment is unread. GitHub logins ignore case, so the
    comparison does; a comment any other account wrote, the Factory's own copy included, is no answer.
    """
    wanted = login.casefold()
    return tuple(
        comment
        for comment in comments
        if comment.author.casefold() == wanted and (since is None or comment.created_at >= since)
    )


def new_reviews(reviews: Sequence[PullReview], login: str, since: datetime | None) -> tuple[PullReview, ...]:
    """The reviews the User wrote that this watch has not read yet, oldest first.

    The rule is `new_comments`' rule: a review at the cursor second counts as new, and the request id of
    its item keeps the second read from writing it again. A review any other account wrote is no answer.
    """
    wanted = login.casefold()
    return tuple(
        review
        for review in reviews
        if review.author.casefold() == wanted and (since is None or review.submitted_at >= since)
    )


def last_seen(comments: Sequence[IssueComment], since: datetime) -> datetime:
    """The cursor after reporting `comments`: the newest of them, or `since` when there is none."""
    return max([since, *(comment.created_at for comment in comments)])


def silver_last_seen(
    comments: Sequence[IssueComment], reviews: Sequence[PullReview], since: datetime
) -> datetime:
    """The cursor after reporting both reads of one Silver PR: the newest of them, else `since`."""
    return max(
        [
            since,
            *(comment.created_at for comment in comments),
            *(review.submitted_at for review in reviews),
        ]
    )


def reply_item(issue: int, comment: IssueComment, opener: str, now: datetime, request_id: str = "") -> Record:
    """One `inbox.item` of `user-reply`: the User's words in `text`, the comment link in `ref`.

    The request id names the comment, so a loop that re-reads it writes no second item. An edited body
    keeps the same id, so the edit is no new item either. An obligation Escalation's answer goes to its
    owner, read from the escalation's `request_id`; any other runner question goes to the DM, because no
    Agent holds the id `runner` (`answered_by`, D31).
    """
    fields = {
        "to": reply_target(opener, request_id),
        "item": USER_REPLY,
        "ref": comment.url,
        "summary": summary(REPLY_HINT.format(issue=issue)),
        **_words(comment.body),
    }
    return Record.create(RUNNER, ITEM, f"{RUNNER}:{USER_REPLY}:{comment.id}", fields, now)


def pr_reply_item(
    pr: int, comment: IssueComment, to: str, now: datetime, before: Escalation | None = None
) -> Record:
    """The PR half of `reply_item`: the answer to an Escalation that is a comment on its PR.

    `before` is the newest question of the Agent when the User wrote this before it was asked.
    """
    fields = {
        "to": to,
        "item": USER_REPLY,
        "ref": comment.url,
        "summary": _hint(PR_REPLY_HINT, before, pr),
        **_words(comment.body),
    }
    return Record.create(RUNNER, ITEM, f"{RUNNER}:{USER_REPLY}:{comment.id}", fields, now)


def pr_review_reply_item(
    pr: int, review: PullReview, to: str, now: datetime, before: Escalation | None = None
) -> Record:
    """`pr_reply_item` for an answer the User gave as a review; it names the review as `review_item` does."""
    fields = {
        "to": to,
        "item": USER_REPLY,
        "ref": review.pull_url,
        "summary": _review_hint(PR_REVIEW_HINT, before, pr, review),
        **_words(review.body),
    }
    return Record.create(RUNNER, ITEM, f"{RUNNER}:{USER_REPLY}:{review.id}", fields, now)


def pr_inline_reply_item(
    pr: int,
    review: PullReview,
    comment_id: int,
    body: str,
    to: str,
    now: datetime,
    before: Escalation | None = None,
) -> Record:
    """`pr_reply_item` for an answer the User gave on a code line.

    The key ends like the one of `inline_comment_item`, so `message_request_ids` knows both as one message.
    `before` is the newest question of the Agent when the User sent this before it was asked.
    """
    fields = {
        "to": to,
        "item": USER_REPLY,
        "ref": f"{review.pull_url}#discussion_r{comment_id}",
        "summary": _hint(PR_REPLY_HINT, before, pr),
        **_words(body),
    }
    return Record.create(RUNNER, ITEM, f"{RUNNER}:{USER_REPLY}:review-comment:{comment_id}", fields, now)


def _hint(answer: str, before: Escalation | None, pr: int) -> str:
    """The summary of the User's words: `answer`, or that they are older than the question `before`."""
    return summary((EARLY_HINT if before else answer).format(pr=pr, **_question(before)))


def _review_hint(answer: str, before: Escalation | None, pr: int, review: PullReview) -> str:
    """`_hint` for a review; both forms name its id and its state."""
    words = {"pr": pr, "review": review.id, "state": review.state, **_question(before)}
    return summary((EARLY_REVIEW_HINT if before else answer).format(**words))


def _question(before: Escalation | None) -> dict[str, str]:
    """The first words of the question and the version it asks about, so the Agent can judge which one it is."""
    if before is None:
        return {}
    question = before.question
    if len(question) > QUESTION_LIMIT:
        question = question[: QUESTION_LIMIT - len(CUT_MARKER)] + CUT_MARKER
    return {"question": question, "version": f" for version {before.sha[:SHORT_SHA]}" if before.sha else ""}


def message_request_ids(request_id: str) -> tuple[str, str]:
    """The two ids one User message on a PR can have: as an Escalation's answer and as a Silver review.

    Which one the watch writes depends on whether the run is parked at that moment, so a reader that has
    either one has the message.
    """
    message = request_id.split(":", 2)[2]
    return f"{RUNNER}:{USER_REPLY}:{message}", f"{RUNNER}:{USER_REVIEW}:{message}"


def plan_reply_item(pr: int, comment: IssueComment, now: datetime) -> Record:
    """The Plan PR half of `reply_item`: the PO gets it, and the summary names the PR."""
    fields = {
        "to": PO,
        "item": USER_REPLY,
        "ref": comment.url,
        "summary": summary(PLAN_REPLY_HINT.format(pr=pr)),
        **_words(comment.body),
    }
    return Record.create(RUNNER, ITEM, f"{RUNNER}:{USER_REPLY}:{comment.id}", fields, now)


def review_item(pr: int, review: PullReview, now: datetime, before: Escalation | None = None) -> Record:
    """One `inbox.item` of `user-review` for a review of a waiting Silver PR.

    It points at the PR, because `gh` answers no permalink for a review, and its text names the review's
    id and state: one PR may hold an approval and a later change request, and the DM must know which one
    it reads. The review's own body is the `text`; each inline comment is its own item. The review's id
    keys the item, so a loop that re-reads it writes no second one.
    """
    fields = {
        "to": DM,
        "item": USER_REVIEW,
        "ref": review.pull_url,
        "summary": _review_hint(REVIEW_HINT, before, pr, review),
        **_words(review.body),
    }
    return Record.create(RUNNER, ITEM, f"{RUNNER}:{USER_REVIEW}:{review.id}", fields, now)


def silver_comment_item(
    pr: int, comment: IssueComment, now: datetime, before: Escalation | None = None
) -> Record:
    """The comment half of `review_item`: the DM gets it, and it points at the comment itself."""
    fields = {
        "to": DM,
        "item": USER_REVIEW,
        "ref": comment.url,
        "summary": _hint(SILVER_COMMENT_HINT, before, pr),
        **_words(comment.body),
    }
    return Record.create(RUNNER, ITEM, f"{RUNNER}:{USER_REVIEW}:{comment.id}", fields, now)


def inline_comment_item(
    pr: int, comment_id: int, body: str, comment_url: str, now: datetime, before: Escalation | None = None
) -> Record:
    """One `inbox.item` of `user-review` for an inline review comment.

    `ref` is the comment's own `#discussion_r<id>` permalink, and the key names the source
    (`review-comment:<id>`) so it never collides with a PR conversation comment's key. The words are the
    comment's own body, cut by `user_words` (CAP-11).
    """
    fields = {
        "to": DM,
        "item": USER_REVIEW,
        "ref": comment_url,
        "summary": _hint(SILVER_COMMENT_HINT, before, pr),
        **_words(body),
    }
    return Record.create(RUNNER, ITEM, f"{RUNNER}:{USER_REVIEW}:review-comment:{comment_id}", fields, now)


def new_issues(issues: Sequence[UserIssue], since: datetime) -> tuple[UserIssue, ...]:
    """The issues the User filed that this watch has not read yet, oldest first.

    An issue whose body carries the Factory marker is the Factory's own: a Release report or an
    Escalation is no problem the User filed (FR-14), so it writes no item. It stays in the read the
    cursor is taken from, so the next loop does not replay it. GitHub times are whole seconds, so an
    issue at the cursor second counts as new, and the request id of its item keeps the second read from
    writing it again.
    """
    return tuple(issue for issue in issues if issue.created_at >= since and not issue.factory)


def last_issue_seen(issues: Sequence[UserIssue], since: datetime) -> datetime:
    """The cursor after reading `issues`: the newest of them, or `since` when there is none.

    Every issue the read returned counts, a Factory-marked one included, because it was read.
    """
    return max([since, *(issue.created_at for issue in issues)])


def issue_item(issue: UserIssue, now: datetime) -> Record:
    """One `inbox.item` of `user-issue` for the DM: the title and the body excerpt, pointing at the issue.

    The hint and the excerpt share the 200-character summary: the excerpt gets what the hint leaves
    (`200 - len(hint) - 3`), and when the title alone leaves less than `ISSUE_EXCERPT_MIN` the title is
    trimmed too, so a long title never pushes the body out of the item. The request id names the issue
    number, so a loop that re-reads the same issue writes no second item.
    """
    title = issue.title
    hint = ISSUE_HINT.format(number=issue.number, title=title)
    budget = SUMMARY_LIMIT - len(hint) - len(ISSUE_SEPARATOR)
    if budget < ISSUE_EXCERPT_MIN:
        title = title[: max(0, len(title) - (ISSUE_EXCERPT_MIN - budget))]
        hint = ISSUE_HINT.format(number=issue.number, title=title)
        budget = SUMMARY_LIMIT - len(hint) - len(ISSUE_SEPARATOR)
    fields = {
        "to": DM,
        "item": USER_ISSUE,
        "ref": issue.url,
        "summary": summary(f"{hint}{ISSUE_SEPARATOR}{issue.excerpt[: max(0, budget)]}"),
        **_words(issue.body),
    }
    return Record.create(RUNNER, ITEM, f"{RUNNER}:{USER_ISSUE}:{issue.number}", fields, now)


def user_words(body: str) -> str:
    """The User's own words for an item: as written, cut at the schema's 4000 characters.

    Whitespace is kept because the Agent acts on the words: a list or a diff in a comment must read as
    the User wrote it. A body past the cap ends with `CUT_MARKER` inside the cap, so the Agent knows an
    instruction may be missing. A body that holds no word answers empty text, and the builder leaves
    `text` out; the field is optional and its schema refuses an empty string.
    """
    words = body.strip()
    if len(words) <= WORDS_LIMIT:
        return words
    return words[: WORDS_LIMIT - len(CUT_MARKER)] + CUT_MARKER


def _words(body: str) -> dict[str, str]:
    """The `text` field when the body holds words, and nothing when it does not."""
    words = user_words(body)
    return {"text": words} if words else {}


def _text(moment: datetime) -> str:
    """A cursor time as every record writes it: ISO-8601 UTC with `Z`."""
    return moment.astimezone(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")


def _moment(value: object) -> datetime | None:
    """A cursor time in UTC; None when the text does not read."""
    if not isinstance(value, str):
        return None
    try:
        moment = datetime.fromisoformat(value)
    except ValueError:
        return None
    return moment if moment.tzinfo is not None else moment.replace(tzinfo=UTC)
