from typing import Protocol

from celestia.shared.domain.types.github_objects import (
    Comment,
    Issue,
    IssueComment,
    NewIssue,
    NewPullRequest,
    PullRequest,
)


class GitHubApi(Protocol):
    """GitHub writes as the runner makes them: `gh` with the App token and the Factory `GH_CONFIG_DIR` (D22).

    Each write takes the body the caller composed, marker included. A failure raises `FactoryError`:
    `CF501` GitHub did not answer or timed out, `CF502` GitHub refused the call, with its message.
    """

    def create_label(self, name: str) -> None:
        """`gh label create <name> --force`: the call that makes a repeat harmless."""
        ...

    def find_pr(self, branch: str) -> PullRequest | None:
        """The open PR whose head is `branch`, so a retried `pr open` returns it (AD-16)."""
        ...

    def open_pr(self, request: NewPullRequest) -> PullRequest: ...

    def find_comment(self, number: int, key: str, review_thread: bool) -> Comment | None:
        """The comment whose body carries `key`: an issue or PR comment, or a review-thread one."""
        ...

    def comment(self, number: int, body: str, in_reply_to: int | None = None) -> Comment:
        """Comment on the PR or issue `number`, or reply in the review thread of `in_reply_to`."""
        ...

    def find_issue(self, key: str) -> Issue | None:
        """The issue the Factory App opened whose body carries `key`, so a retried open returns it."""
        ...

    def open_issue(self, request: NewIssue) -> Issue: ...

    def close_issue(self, number: int) -> None:
        """`gh issue close <n> --reason completed`: closing a closed issue is harmless, so a retry is safe."""
        ...

    def issue_comments(self, number: int) -> tuple[IssueComment, ...]:
        """`gh issue view <n> --json comments`: every comment of the issue, oldest first (D21)."""
        ...
