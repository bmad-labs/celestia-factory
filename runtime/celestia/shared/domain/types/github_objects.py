"""The GitHub objects a Factory write makes and the lookup returns (AD-16)."""

from dataclasses import dataclass


@dataclass(frozen=True)
class NewPullRequest:
    """One `gh pr create`: the head is the Agent's own branch and the base comes from the PR kind."""

    branch: str
    base: str
    title: str
    body: str


@dataclass(frozen=True)
class PullRequest:
    """An open PR: the lookup by head branch and the answer of `gh pr create`."""

    number: int
    url: str


@dataclass(frozen=True)
class Comment:
    """One issue comment or review-thread reply."""

    id: int
    url: str


@dataclass(frozen=True)
class NewIssue:
    """One `gh issue create`; `assignee` is the User's login, or None."""

    title: str
    body: str
    labels: tuple[str, ...] = ()
    assignee: str | None = None


@dataclass(frozen=True)
class Issue:
    """An issue the lookup by key found, or the answer of `gh issue create`."""

    number: int
    url: str
