"""Test fakes for the GitHub write use cases: GitHub, the registry and the one config setting they read."""

from dataclasses import dataclass, field
from types import SimpleNamespace

from celestia.shared.domain.types.github_objects import (
    Comment,
    Issue,
    NewIssue,
    NewPullRequest,
    PullRequest,
)
from celestia.utils.factory_error import FactoryError

PR = PullRequest(42, "https://github.com/acme/shop/pull/42")
COMMENT = Comment(1003, "https://github.com/acme/shop/pull/42#discussion_r1003")
ISSUE = Issue(60, "https://github.com/acme/shop/issues/60")


@dataclass
class FakeGitHub:
    """One fixed object per write; a `existing_*` value is what the lookup before the write returns."""

    existing_pr: PullRequest | None = None
    existing_comment: Comment | None = None
    existing_issue: Issue | None = None
    label_error: FactoryError | None = None
    created_labels: list[str] = field(default_factory=list)
    lookups: list[tuple] = field(default_factory=list)
    pulled: list[NewPullRequest] = field(default_factory=list)
    closed: list[int] = field(default_factory=list)
    commented: list[tuple[int, str, int | None]] = field(default_factory=list)
    issued: list[NewIssue] = field(default_factory=list)

    def create_label(self, name: str) -> None:
        if self.label_error is not None:
            raise self.label_error
        self.created_labels.append(name)

    def find_pr(self, branch: str) -> PullRequest | None:
        self.lookups.append(("pr", branch))
        return self.existing_pr

    def open_pr(self, request: NewPullRequest) -> PullRequest:
        self.pulled.append(request)
        return PR

    def find_comment(self, number: int, key: str, review_thread: bool) -> Comment | None:
        self.lookups.append(("comment", number, key, review_thread))
        return self.existing_comment

    def comment(self, number: int, body: str, in_reply_to: int | None = None) -> Comment:
        self.commented.append((number, body, in_reply_to))
        return COMMENT

    def find_issue(self, key: str) -> Issue | None:
        self.lookups.append(("issue", key))
        return self.existing_issue

    def open_issue(self, request: NewIssue) -> Issue:
        self.issued.append(request)
        return ISSUE

    def close_issue(self, number: int) -> None:
        self.closed.append(number)

    def open_pulls(self) -> tuple:
        """No Plan PR waits in these tests; the watch reads an empty list."""
        return ()

    def pull_comments(self, number: int) -> tuple:
        return ()

    def main_sha(self) -> str:
        """The watch stores this head each loop; no test here moves `main`."""
        return "9d4e0f1a2b3c4d5e6f708192a3b4c5d6e7f80912"


@dataclass
class FakeSessions:
    """The registry as the display-name lookup reads it."""

    entries: tuple = ()

    def sessions(self) -> list:
        return list(self.entries)


class FakeConfig:
    """The settings a GitHub write reads: the User's login, the `always_review` globs and the board."""

    def __init__(
        self, login: str = "phanes", always_review: tuple[str, ...] = (), project_number: int = 3
    ) -> None:
        self.login = login
        self.always_review = always_review
        self.project_number = project_number

    def load(self):
        return SimpleNamespace(
            factory=SimpleNamespace(
                user_github_login=self.login,
                always_review=self.always_review,
                board_project_number=self.project_number,
            )
        )
