"""Test fakes for the GitHub write use cases: GitHub, the registry and the one config setting they read."""

from dataclasses import dataclass, field
from types import SimpleNamespace

from celestia.shared.domain.apis.fakes import FakeQuestionThread
from celestia.shared.domain.constants.branches import STAGING_BRANCH
from celestia.shared.domain.types.github_objects import (
    Comment,
    Issue,
    NewIssue,
    NewPullRequest,
    NewReview,
    PullRequest,
    PullRequestState,
    Review,
)
from celestia.utils.factory_error import FactoryError

PR = PullRequest(42, "https://github.com/acme/shop/pull/42")
COMMENT = Comment(1003, "https://github.com/acme/shop/pull/42#discussion_r1003")
ISSUE = Issue(60, "https://github.com/acme/shop/issues/60")
REVIEW = Review(1000, "https://github.com/acme/shop/pull/42#pullrequestreview-1000")


@dataclass
class FakeGitHub(FakeQuestionThread):
    """One fixed object per write; a `existing_*` value is what the lookup before the write returns."""

    existing_pr: PullRequest | None = None
    existing_comment: Comment | None = None
    existing_issue: Issue | None = None
    existing_review: Review | None = None
    checks: tuple = ()
    repo_checks: tuple = ()
    head_sha: str = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
    pull: int | None = 42
    merged_at: str | None = "2026-11-02T08:45:00Z"
    comment_bodies: tuple = ()
    head_branch: str = "story/5-9"
    pr_state: str = "closed"
    pr_body: str = "The work.\n\n<!-- factory-agent=po; key=pr:plan/epic-2:0a1b2c3d4e5f -->"
    by_factory: bool = True
    open_pull_list: tuple = ()
    merged_by_branch: dict[str, tuple] = field(default_factory=dict)
    merged_error: FactoryError | None = None
    bodies: dict[int, str] = field(default_factory=dict)
    paths_by_pull: dict[int, tuple] = field(default_factory=dict)
    label_error: FactoryError | None = None
    comment_error: FactoryError | None = None
    created_labels: list[str] = field(default_factory=list)
    categories: list[tuple[int, str]] = field(default_factory=list)
    lookups: list[tuple] = field(default_factory=list)
    pulled: list[NewPullRequest] = field(default_factory=list)
    closed: list[int] = field(default_factory=list)
    commented: list[tuple[int, str, int | None]] = field(default_factory=list)
    issued: list[NewIssue] = field(default_factory=list)
    reviewed: list[tuple[int, NewReview]] = field(default_factory=list)
    ended: list[int] = field(default_factory=list)

    def create_label(self, name: str) -> None:
        if self.label_error is not None:
            raise self.label_error
        self.created_labels.append(name)

    def add_category_label(self, number: int, category: str) -> None:
        self.categories.append((number, category))
        if self.label_error is not None:
            raise self.label_error

    def find_pr(self, branch: str) -> PullRequest | None:
        self.lookups.append(("pr", branch))
        return self.existing_pr

    def open_pr(self, request: NewPullRequest) -> PullRequest:
        self.pulled.append(request)
        return PR

    def merged_pulls(self, branch: str) -> tuple:
        self.lookups.append(("merged", branch))
        if self.merged_error is not None:
            raise self.merged_error
        return self.merged_by_branch.get(branch, ())

    def pull_paths(self, number: int) -> tuple:
        return self.paths_by_pull.get(number, ())

    def find_comment(self, number: int, key: str, review_thread: bool) -> Comment | None:
        self.lookups.append(("comment", number, key, review_thread))
        return self.existing_comment

    def comment(self, number: int, body: str, in_reply_to: int | None = None) -> Comment:
        if self.comment_error is not None:
            raise self.comment_error
        self.commented.append((number, body, in_reply_to))
        self.write(number, body)
        return COMMENT

    def find_issue(self, key: str) -> Issue | None:
        self.lookups.append(("issue", key))
        return self.existing_issue

    def open_issue(self, request: NewIssue) -> Issue:
        self.issued.append(request)
        return ISSUE

    def close_issue(self, number: int) -> None:
        self.closed.append(number)

    def check_runs(self, sha: str) -> tuple:
        """The CI checks the review gate reads; a test seeds them, and none means no check ran."""
        return self.checks

    def repo_check_runs(self, sha: str) -> tuple:
        """The jobs of the repo's own workflows the packet lists; a test seeds them."""
        return self.repo_checks

    def pull_for_commit(self, sha: str, base: str = STAGING_BRANCH) -> int | None:
        """The merge PR the readiness loop reads; a test seeds one, and None means a sync push."""
        return self.pull

    def merged_pulls_for_commit(self, sha: str, base: str = STAGING_BRANCH) -> tuple[int, ...]:
        """Every merged PR a test seeds; None means a sync push."""
        return () if self.pull is None else (self.pull,)

    def read_pr(self, number: int) -> PullRequestState:
        return PullRequestState(
            number,
            f"https://github.com/acme/shop/pull/{number}",
            self.head_sha,
            self.head_branch,
            "staging",
            self.pr_state,
            self.merged_at,
            "5-9: readiness",
            body=self.bodies.get(number, self.pr_body),
            by_factory=self.by_factory,
        )

    def close_pr(self, number: int) -> None:
        self.ended.append(number)

    def find_review(self, number: int, sha: str, body: str) -> Review | None:
        self.lookups.append(("review", number, sha, body))
        return self.existing_review

    def pull_comment_bodies(self, number: int) -> tuple:
        """The PR comments a repair reads; a test seeds them, and none means none landed."""
        return self.comment_bodies

    def review_comments(self, number: int, review_id: int) -> tuple:
        """The review's own inline comments, with the id a reply names, as the fake review carries them."""
        for _, review in self.reviewed:
            return tuple(
                (1001 + index, comment.path, comment.line, comment.body)
                for index, comment in enumerate(review.comments)
            )
        return ()

    def create_review(self, number: int, review: NewReview) -> Review:
        self.reviewed.append((number, review))
        return REVIEW

    def open_pulls(self) -> tuple:
        """The open PRs a test seeds; none for the watch tests."""
        return self.open_pull_list

    def user_issues(self, login: str) -> tuple:
        """No issue the User filed waits in these tests; the watch reads an empty list."""
        return ()

    def pull_comments(self, number: int) -> tuple:
        return ()

    def main_sha(self, main_branch) -> str:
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
        self,
        login: str = "phanes",
        always_review: tuple[str, ...] = (),
        project_number: int = 3,
    ) -> None:
        self.login = login
        self.always_review = always_review
        self.project_number = project_number

    def load(self):
        return SimpleNamespace(
            factory=SimpleNamespace(
                user_github_login=self.login,
                board_owner=None,
                always_review=self.always_review,
                board_project_number=self.project_number,
            )
        )
