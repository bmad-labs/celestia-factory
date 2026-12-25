"""Test fake for the GitHub calls a question to the User makes: the comments and reviews of one place."""

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta

from celestia.shared.domain.types.github_objects import Comment, IssueComment, PullReview, ReviewThread

# `gh` names the App without the ending `bot_login` carries.
APP_SLUG = "celestia-factory"
ASKED_AT = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)


def finding_thread(
    comment_id: int = 1001,
    *,
    inline: bool = True,
    settled: bool = False,
    last: IssueComment | None = None,
    author: str = f"{APP_SLUG}[bot]",
) -> ReviewThread:
    """One finding of the Review Lead as GitHub holds it; `last` is the newest reply of an inline thread."""
    text = f"1. [blocking] FR-12: finding {comment_id}"
    if inline:
        url = f"https://github.com/acme/shop/pull/42#discussion_r{comment_id}"
        body = text
    else:
        url = f"https://github.com/acme/shop/pull/42#issuecomment-{comment_id}"
        marker = "<!-- factory-agent=review-lead; key=review.verdict:1-2:42-3f9a1c2b7d4e#1 -->"
        body = f"**[Neuvillette · Review Lead]**\n\n{text}\n\n{marker}"
    first = IssueComment(comment_id, author, ASKED_AT, url, body)
    return ReviewThread(f"NODE_{comment_id}", inline, settled, first, last or first)


@dataclass(kw_only=True)
class FakeQuestionThread:
    """The comments GitHub holds per number; each write is one second after the last one."""

    thread: dict[int, list[IssueComment]] = field(default_factory=dict)
    thread_reviews: dict[int, list[PullReview]] = field(default_factory=dict)
    assigned: list[tuple[int, str]] = field(default_factory=list)
    edited: list[tuple[int, str]] = field(default_factory=list)
    assign_error: Exception | None = None
    edit_error: Exception | None = None
    written_count: int = 0
    threads: tuple[ReviewThread, ...] = ()
    resolved: list[str] = field(default_factory=list)
    hidden: list[str] = field(default_factory=list)

    def review_threads(self, number: int) -> tuple[ReviewThread, ...]:
        return self.threads

    def resolve_thread(self, node_id: str) -> None:
        self.resolved.append(node_id)

    def hide_comment(self, node_id: str) -> None:
        self.hidden.append(node_id)

    def issue_comments(self, number: int) -> tuple[IssueComment, ...]:
        return tuple(self.thread.get(number, ()))

    def pull_reviews(self, number: int) -> tuple[PullReview, ...]:
        return tuple(self.thread_reviews.get(number, ()))

    def bot_login(self) -> str:
        return f"{APP_SLUG}[bot]"

    def assign(self, number: int, login: str) -> None:
        if self.assign_error is not None:
            raise self.assign_error
        self.assigned.append((number, login))

    def edit_comment(self, comment_id: int, body: str) -> Comment:
        if self.edit_error is not None:
            raise self.edit_error
        self.edited.append((comment_id, body))
        for entries in self.thread.values():
            for index, entry in enumerate(entries):
                if entry.id == comment_id:
                    entries[index] = replace(entry, body=body)
                    return Comment(entry.id, entry.url)
        raise AssertionError(f"no comment {comment_id}")

    def write(self, number: int, body: str, author: str = APP_SLUG) -> Comment:
        """One comment on the place, by the App or by the account the test names."""
        self.written_count += 1
        comment_id = 5000 + self.written_count
        url = f"https://github.com/acme/shop/pull/{number}#issuecomment-{comment_id}"
        moment = ASKED_AT + timedelta(seconds=self.written_count)
        self.thread.setdefault(number, []).append(IssueComment(comment_id, author, moment, url, body))
        return Comment(comment_id, url)

    def review(self, number: int, author: str, state: str = "COMMENTED") -> None:
        """One review of the PR, submitted after everything the thread holds."""
        self.written_count += 1
        moment = ASKED_AT + timedelta(seconds=self.written_count)
        self.thread_reviews.setdefault(number, []).append(
            PullReview(
                f"PRR_{self.written_count}",
                author,
                state,
                moment,
                f"https://github.com/acme/shop/pull/{number}",
            )
        )
