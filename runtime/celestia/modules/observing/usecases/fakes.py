"""Test fakes for the observing use cases."""

from dataclasses import dataclass, field
from types import SimpleNamespace
from typing import Any

from celestia.shared.domain.rules.change_issue import CHANGE_ISSUES
from celestia.shared.domain.types.github_objects import (
    IssueComment,
    OpenPull,
    PullRequestState,
    PullReview,
    UserIssue,
)
from celestia.shared.domain.types.health_problem import HealthProblem
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class FakeRecords:
    """Keeps every append in memory; `error` makes every append raise it."""

    def __init__(self, error: Exception | None = None) -> None:
        self.appended: list[tuple[str, Any]] = []
        self.error = error
        self.paths: dict[str, list[Any]] = {}

    def append(self, path: str, record):
        if self.error is not None:
            raise self.error
        self.appended.append((path, record))
        self.paths.setdefault(path, []).append(record)
        return record

    def tail(self, path: str, count: int):
        return self.paths.get(path, [])[-count:]

    def records(self, path: str):
        return list(self.paths.get(path, []))

    def log_paths(self, pattern: str):
        return []

    def find_by_request_id(self, path: str, request_id: str):
        return None


class FakeConfig:
    """A config that loads to `term_set` and `user_github_login`, or raises `error` instead."""

    def __init__(
        self,
        term_set=None,
        error: FactoryError | None = None,
        login: str = "octocat",
        director_merges: bool = False,
        gold_approver: str = "factory",
        silver_approver: str = "user",
        bronze_approver: str = "user",
    ) -> None:
        self.bronze_approver = bronze_approver
        self.gold_approver = gold_approver
        self.silver_approver = silver_approver
        self.director_merges = director_merges
        self.term_set = term_set
        self.error = error
        self.login = login

    def load(self):
        if self.error is not None:
            raise self.error
        return SimpleNamespace(
            term_set=self.term_set,
            factory=SimpleNamespace(
                user_github_login=self.login,
                director_merges_proposals=self.director_merges,
                gold_approver=self.gold_approver,
                silver_approver=self.silver_approver,
                bronze_approver=self.bronze_approver,
            ),
        )


class FakeHealth:
    """The open problems by key, as `registry/health.json` holds them."""

    def __init__(self) -> None:
        self.open: dict[str, HealthProblem] = {}

    def problems(self):
        return list(self.open.values())

    def add(self, key: str, message: str, now) -> None:
        self.open[key] = HealthProblem(key, message, now)

    def remove(self, key: str) -> None:
        self.open.pop(key, None)


class FakeSpool:
    def __init__(self, reports: list[dict[str, Any]] | None = None) -> None:
        self.reports = list(reports or [])
        self.drained = 0

    def append(self, report: dict[str, Any]) -> None:
        self.reports.append(report)

    def drain(self) -> list[dict[str, Any]]:
        self.drained += 1
        reports, self.reports = self.reports, []
        return reports


class FakeRegistry:
    """The registered sessions, in memory; a session needs only `agent_id` and `pid`."""

    def __init__(self, sessions=()) -> None:
        self.registered = list(sessions)

    def sessions(self):
        return self.registered

    def save(self, session) -> None:
        kept = [entry for entry in self.registered if entry.agent_id != session.agent_id]
        self.registered = [*kept, session]


class FakeJournal:
    def note(self, path):
        pass


@dataclass
class FakeSnapshots:
    """One snapshot in memory; `writes` counts its replaces, so a quiet loop is visible. The daily issue and
    the Blueprint reviews, which the watch reads beside its own file, stand in `others`."""

    document: dict[str, Any] | None = None
    writes: int = 0
    others: dict[str, dict[str, Any]] = field(default_factory=dict)

    def read(self, name: str) -> dict[str, Any] | None:
        if _is_other(name):
            return self.others.get(name)
        return None if self.document is None else dict(self.document)

    def replace(self, name: str, document) -> None:
        if _is_other(name):
            self.others[name] = document
            return
        self.document = dict(document)
        self.writes += 1


def _is_other(name: str) -> bool:
    return name == CHANGE_ISSUES or name.startswith("blueprint-reviews/")


@dataclass
class FakeGitHub:
    """The watch's calls: an issue's or a PR's comments, a PR's reviews, the open PR list, the issues the
    User filed, the head of `main`, and the error GitHub answered."""

    comments: dict[int, tuple[IssueComment, ...]] = field(default_factory=dict)
    reviews: dict[int, tuple[PullReview, ...]] = field(default_factory=dict)
    inline_comments: tuple[IssueComment, ...] = ()
    inline_error: Exception | None = None
    inline_errors_left: int = 0
    inline_reads: int = 0
    review_lines: dict[int, tuple] = field(default_factory=dict)
    pulls: tuple[OpenPull, ...] = ()
    issues: tuple[UserIssue, ...] = ()
    head: str = "9d4e0f1a2b3c4d5e6f708192a3b4c5d6e7f80912"
    error: FactoryError | None = None
    list_error: FactoryError | None = None
    issue_error: FactoryError | None = None
    head_error: FactoryError | None = None
    failing: frozenset[int] = frozenset()
    issue_states: dict[int, str] = field(default_factory=dict)
    pr_states: dict[int, PullRequestState] = field(default_factory=dict)
    pr_error: FactoryError | None = None
    pr_reads: list[int] = field(default_factory=list)
    closed: list[int] = field(default_factory=list)
    label_error: FactoryError | None = None
    manual_labels: list[int] = field(default_factory=list)
    grade_labels: list[tuple[int, str]] = field(default_factory=list)
    categories: list[tuple[int, str]] = field(default_factory=list)
    assigned: list[tuple[int, str]] = field(default_factory=list)
    assign_error: FactoryError | None = None
    unassigned: list[tuple[int, str]] = field(default_factory=list)
    unassign_error: FactoryError | None = None
    paths: dict[int, tuple[str, ...]] = field(default_factory=dict)
    paths_error: FactoryError | None = None
    unreadable: frozenset[int] = frozenset()
    path_reads: list[int] = field(default_factory=list)
    asked: list[int] = field(default_factory=list)
    reviewed: list[int] = field(default_factory=list)
    issue_reads: list[str] = field(default_factory=list)
    listed: int = 0
    heads: int = 0
    head_branches: list[str] = field(default_factory=list)

    def issue_comments(self, number: int) -> tuple[IssueComment, ...]:
        self.asked.append(number)
        if self.error is not None:
            raise self.error
        if number in self.failing:
            raise FactoryError(ErrorCode.GITHUB_REJECTED, "HTTP 404: Not Found")
        return self.comments.get(number, ())

    def issue_state(self, number: int) -> str:
        if self.error is not None:
            raise self.error
        return self.issue_states.get(number, "OPEN")

    def pull_comments(self, number: int) -> tuple[IssueComment, ...]:
        return self.issue_comments(number)

    def pull_reviews(self, number: int) -> tuple[PullReview, ...]:
        self.reviewed.append(number)
        if self.error is not None:
            raise self.error
        if number in self.failing:
            raise FactoryError(ErrorCode.GITHUB_REJECTED, "HTTP 404: Not Found")
        return self.reviews.get(number, ())

    def review_comments(self, number: int, review_id: int) -> tuple:
        return self.review_lines.get(review_id, ())

    def pull_inline_comments(self, number: int) -> tuple[IssueComment, ...]:
        self.inline_reads += 1
        if self.inline_errors_left > 0:
            self.inline_errors_left -= 1
            if self.inline_error is not None:
                raise self.inline_error
            raise FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "the inline read was cut")
        return self.inline_comments

    def open_pulls(self) -> tuple[OpenPull, ...]:
        self.listed += 1
        if self.list_error is not None:
            raise self.list_error
        return self.pulls

    def pull_paths(self, number: int) -> tuple[str, ...]:
        self.path_reads.append(number)
        if self.paths_error is not None:
            raise self.paths_error
        if number in self.unreadable:
            raise FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "the files read was cut")
        return self.paths[number]

    def assign(self, number: int, login: str) -> None:
        self.assigned.append((number, login))
        if self.assign_error is not None:
            raise self.assign_error

    def unassign(self, number: int, login: str) -> None:
        self.unassigned.append((number, login))
        if self.unassign_error is not None:
            raise self.unassign_error

    def bot_login(self) -> str:
        return "celestia-factory[bot]"

    def add_category_label(self, number: int, category: str) -> None:
        self.categories.append((number, category))
        if self.label_error is not None:
            raise self.label_error

    def set_grade_label(self, number: int, grade: str) -> None:
        self.grade_labels.append((number, grade))
        if self.label_error is not None:
            raise self.label_error

    def add_manual_label(self, number: int) -> None:
        self.manual_labels.append(number)
        if self.label_error is not None:
            raise self.label_error

    def user_issues(self, login: str) -> tuple[UserIssue, ...]:
        self.issue_reads.append(login)
        if self.issue_error is not None:
            raise self.issue_error
        return self.issues

    def main_sha(self, main_branch) -> str:
        self.heads += 1
        self.head_branches.append(main_branch.name)
        if self.head_error is not None:
            raise self.head_error
        return self.head

    def read_pr(self, number: int) -> PullRequestState:
        self.pr_reads.append(number)
        if self.pr_error is not None:
            raise self.pr_error
        return self.pr_states.get(number, _open_state(number))

    def close_issue(self, number: int) -> None:
        self.closed.append(number)


def _open_state(number: int) -> PullRequestState:
    """A PR nobody closed or merged, so a test that seeds no state keeps the watch quiet."""
    return PullRequestState(
        number,
        f"https://github.com/acme/shop/pull/{number}",
        "a" * 40,
        "story/5-8-x",
        "staging",
        "OPEN",
        None,
        "a Story PR",
    )


def alert_params(**changes) -> dict[str, Any]:
    params = {
        "rule": "protected-path",
        "agent_id": "review-lead",
        "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
        "tool": "Write",
        "target": ".github/workflows/ci.yml",
        "request_id": "a" * 32,
    }
    return params | changes
