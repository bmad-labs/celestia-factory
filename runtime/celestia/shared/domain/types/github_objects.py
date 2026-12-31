"""The GitHub objects a Factory write makes and the lookup returns (AD-16)."""

from dataclasses import dataclass
from datetime import datetime


@dataclass(frozen=True)
class NewPullRequest:
    """One `gh pr create`: the head is the Agent's own branch and the base comes from the PR kind.

    `draft` and `assignee` are RD-6's: the PO's Plan PR with the split question opens as a draft assigned
    to the User, so GitHub notifies the User. Every other PR keeps both unset.
    """

    branch: str
    base: str
    title: str
    body: str
    draft: bool = False
    assignee: str | None = None


@dataclass(frozen=True)
class PullRequest:
    """An open PR: the lookup by head branch and the answer of `gh pr create`."""

    number: int
    url: str


@dataclass(frozen=True)
class MergedPull:
    """A merged PR of one branch, with the body that carries the key of the request that opened it."""

    number: int
    url: str
    body: str


@dataclass(frozen=True)
class PullRequestState:
    """One PR as `gh pr view` reads it: its head SHA and branch, its base, its state, and when it merged.

    The merge path picks its branch by the head name (AD-16 Plan branch); the merged time is FR-22
    evidence; the title becomes the squash subject (`<Story id>: <PR title> (#<n>)`). `by_factory` is True
    when the Factory's App opened it.
    """

    number: int
    url: str
    head_sha: str
    head_branch: str
    base_branch: str
    state: str
    merged_at: str | None
    title: str
    is_draft: bool = False
    labels: tuple[str, ...] = ()
    body: str = ""
    by_factory: bool = False


@dataclass(frozen=True)
class OpenPull:
    """One open PR of the repository, as the watch lists them (D21).

    `by_factory` is True when the Factory's App opened it from a branch of this repository.
    """

    number: int
    branch: str
    base: str = ""
    labels: tuple[str, ...] = ()
    by_factory: bool = False
    is_draft: bool = False
    assignees: tuple[str, ...] = ()
    head_sha: str = ""


@dataclass(frozen=True)
class CheckRun:
    """One CI check of a SHA: its id, its name, whether it finished, how it went, and its output.

    `summary` is the run's `output.summary`: the report a reader needs when a check is red. GitHub lists
    no guaranteed order, and a superseded attempt stays listed beside its retry, so the id is the fact
    that decides which attempt is the newest.
    """

    name: str
    status: str
    conclusion: str | None
    id: int | None = None
    summary: str | None = None


@dataclass(frozen=True)
class Comment:
    """One issue comment or review-thread reply."""

    id: int
    url: str


@dataclass(frozen=True)
class Review:
    """One GitHub review: the lookup by key and the answer of the create call."""

    id: int
    url: str


@dataclass(frozen=True)
class ReviewComment:
    """One inline comment of a review: the file and line it is about, and its body."""

    path: str
    line: int
    body: str


@dataclass(frozen=True)
class NewReview:
    """One `gh api .../pulls/<n>/reviews --method POST`: one comment per finding on its line."""

    commit_id: str
    body: str
    comments: tuple[ReviewComment, ...] = ()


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


@dataclass(frozen=True)
class UserIssue:
    """One issue the User filed, as the watch reads it (D21, FR-14).

    The excerpt is the body's head: the DM's item names the problem, and the PO writes the fix Story
    from it without a second GitHub read. `body` is the full body the item's `text` carries (CAP-11).
    `factory` is true when the full body carries the Factory marker, so the watch keeps the issue for
    the cursor and the rule drops it from the items.
    """

    number: int
    url: str
    title: str
    created_at: datetime
    excerpt: str
    factory: bool = False
    body: str = ""


@dataclass(frozen=True)
class IssueComment:
    """One comment on an issue: who wrote it, when, where it is, and the words it holds (D21, CAP-11).

    The inbox item carries `body` in its `text`, so the Agent reads the User's answer without a second
    GitHub read; `url` stays the link it can open. `review_id` is the review that holds a comment on a code
    line; its `created_at` is the time it was written, and the review says when it was sent.
    """

    id: int
    author: str
    created_at: datetime
    url: str
    body: str = ""
    review_id: int | None = None


@dataclass(frozen=True)
class ReviewThread:
    """One place of discussion on a PR: an inline review thread, or one comment at PR level.

    GitHub can resolve a thread and can only hide a comment, so `settled` is true for both. `node_id` is
    the id its GraphQL API takes. A comment at PR level has no replies: `first` and `last` are the same.
    """

    node_id: str
    inline: bool
    settled: bool
    first: IssueComment
    last: IssueComment


@dataclass(frozen=True)
class PullReview:
    """One review of a PR: its node id, who wrote it, its state, when, its words, and its inline bodies.

    `gh api .../pulls/<n>/reviews --paginate` answers no permalink for a review, so `pull_url` is the PR's
    own link: the reader opens the PR, and the node id keeps the item key stable across the read change and
    a second loop from reporting the same review twice. `numeric_id` is the database id the inline-comment
    read names. `body` is the review's own text, which the `user-review` item carries in `text` (CAP-11).
    Each inline comment is its own item, keyed by its comment id.
    """

    id: str
    author: str
    state: str
    submitted_at: datetime
    pull_url: str
    body: str = ""
    numeric_id: int | None = None
