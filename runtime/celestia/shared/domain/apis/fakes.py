"""Test fake for the GitHub calls a question to the User makes: the comments and reviews of one place."""

from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta

from celestia.shared.domain.types.github_objects import Comment, IssueComment, PullReview

# `gh` names the App without the ending `bot_login` carries.
APP_SLUG = "celestia-factory"
ASKED_AT = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)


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
