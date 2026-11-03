from typing import Protocol

from celestia.shared.domain.types.board import BoardField, BoardProject
from celestia.shared.domain.types.github_objects import (
    CheckRun,
    Comment,
    Issue,
    IssueComment,
    NewIssue,
    NewPullRequest,
    OpenPull,
    PullRequest,
    PullRequestState,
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

    def read_pr(self, number: int) -> PullRequestState:
        """`gh pr view <n> --json number,url,headRefOid,headRefName,state,mergedAt,baseRefName`."""
        ...

    def open_pulls(self) -> tuple[OpenPull, ...]:
        """`gh pr list --state open --json number,headRefName`: the Plan PRs the watch can see (D21)."""
        ...

    def main_sha(self) -> str:
        """`gh api repos/<r>/commits/main`: the head of `main`, which the watch stores each loop (D21)."""
        ...

    def pull_comments(self, number: int) -> tuple[IssueComment, ...]:
        """`gh pr view <n> --json comments`: every comment of the PR, oldest first (D21)."""
        ...

    def post_check_run(self, name: str, sha: str, external_id: str, title: str, summary: str) -> None:
        """`gh api repos/<r>/check-runs --method POST --input -`: the gate's pass mark before a merge."""
        ...

    def merge_pr(self, number: int, sha: str) -> None:
        """`gh pr merge <n> --squash --match-head-commit <sha>`: GitHub refuses when the head moved."""
        ...

    def check_runs(self, sha: str) -> tuple[CheckRun, ...]:
        """`gh api repos/<r>/commits/<sha>/check-runs --paginate`: the CI checks of one SHA."""
        ...

    def issue_author(self, number: int) -> str:
        """`gh issue view <n> --json author`: the login that filed the issue (FR-22 evidence)."""
        ...

    def board_read(self, owner: str, number: int) -> BoardProject:
        """`gh project view` and `gh project field-list`: the project id and every field id (D15)."""
        ...

    def board_create_field(self, owner: str, number: int, name: str, data_type: str) -> BoardField:
        """`gh project field-create`: the field the board has none of, created as `TEXT` or `NUMBER`."""
        ...

    def board_add_item(self, owner: str, number: int, issue: int) -> str:
        """`gh project item-add`: the accepted item's id, so the next sync edits it instead of adding it."""
        ...

    def board_set(self, item: str, project_id: str, field_id: str, value: str | int) -> None:
        """`gh project item-edit`: one `TEXT` or `NUMBER` field of one non-draft item."""
        ...

    def board_set_single_select(self, item: str, project_id: str, field_id: str, option_id: str) -> None:
        """`gh project item-edit --single-select-option-id`: the one flag a `SINGLE_SELECT` field takes."""
        ...
