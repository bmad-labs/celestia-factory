from typing import Protocol

from celestia.shared.domain.constants.branches import STAGING_BRANCH
from celestia.shared.domain.types.board import BoardField, BoardProject
from celestia.shared.domain.types.github_objects import (
    CheckRun,
    Comment,
    Issue,
    IssueComment,
    MergedPull,
    NewIssue,
    NewPullRequest,
    NewReview,
    OpenPull,
    PullRequest,
    PullRequestState,
    PullReview,
    Review,
    ReviewThread,
    UserIssue,
)
from celestia.shared.domain.types.main_branch import MainBranch


class ReviewLineRefused(Exception):
    """GitHub refused a review with `HTTP 422`: an inline comment names a line outside the diff."""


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

    def merged_pulls(self, branch: str) -> tuple[MergedPull, ...]:
        """`gh pr list --head <branch> --state merged`: each merged PR whose head branch had this name."""
        ...

    def find_comment(self, number: int, key: str, review_thread: bool) -> Comment | None:
        """The comment whose body carries `key`: an issue or PR comment, or a review-thread one."""
        ...

    def comment(self, number: int, body: str, in_reply_to: int | None = None) -> Comment:
        """Comment on the PR or issue `number`, or reply in the review thread of `in_reply_to`."""
        ...

    def edit_comment(self, comment_id: int, body: str) -> Comment:
        """`gh api repos/<r>/issues/comments/<id> --method PATCH`: replace the body of a PR or issue comment."""
        ...

    def set_grade_label(self, number: int, grade: str) -> None:
        """`gh pr edit <n> --add-label <grade>`, and `--remove-label` for the other grades (FR-33)."""
        ...

    def add_category_label(self, number: int, category: str) -> None:
        """`gh pr edit <n> --add-label <category>`: what the PR is for; every other label stays."""
        ...

    def add_manual_label(self, number: int) -> None:
        """`gh pr edit <n> --add-label Manual`: only the User can merge this PR; every other label stays."""
        ...

    def assign(self, number: int, login: str) -> None:
        """`gh pr edit <n> --add-assignee <login>`: adding the same assignee twice is harmless."""
        ...

    def unassign(self, number: int, login: str) -> None:
        """`gh pr edit <n> --remove-assignee <login>`: removing one who is not assigned is harmless."""
        ...

    def close_pr(self, number: int) -> None:
        """`gh pr close <n>`: closing a closed PR is harmless, and the branch stays."""
        ...

    def find_issue(self, key: str) -> Issue | None:
        """The issue the Factory App opened whose body carries `key`, so a retried open returns it."""
        ...

    def open_issue(self, request: NewIssue) -> Issue: ...

    def close_issue(self, number: int) -> None:
        """`gh issue close <n> --reason completed`: closing a closed issue is harmless, so a retry is safe."""
        ...

    def edit_issue(self, number: int, body: str) -> None:
        """`gh issue edit <n> --body-file -`: replace the whole body, so a repeat is harmless (D32)."""
        ...

    def issue_comments(self, number: int) -> tuple[IssueComment, ...]:
        """`gh issue view <n> --json comments`: every comment of the issue, oldest first (D21)."""
        ...

    def issue_state(self, number: int) -> str:
        """`gh issue view <n> --json state`: `OPEN` or `CLOSED`, so a closed issue ends the watch."""
        ...

    def user_issues(self, login: str) -> tuple[UserIssue, ...]:
        """`gh issue list --author <login>`: the issues the User filed, newest first (D21, FR-14)."""
        ...

    def read_pr(self, number: int) -> PullRequestState:
        """`gh pr view <n> --json number,url,headRefOid,headRefName,state,mergedAt,baseRefName,title,isDraft,labels,body,author`."""
        ...

    def open_pulls(self) -> tuple[OpenPull, ...]:
        """`gh pr list --state open`: each open PR's branches, labels and opener, for the watch (D21)."""
        ...

    def pull_paths(self, number: int) -> tuple[str, ...]:
        """`gh api repos/<r>/pulls/<n>/files --paginate`: every changed path, the old name of a moved file too."""
        ...

    def main_sha(self, main_branch: MainBranch) -> str:
        """`gh api repos/<r>/commits/<main_branch>`: the head of `main`, which the watch stores each loop (D21)."""
        ...

    def pull_comments(self, number: int) -> tuple[IssueComment, ...]:
        """`gh pr view <n> --json comments`: every comment of the PR, oldest first (D21)."""
        ...

    def pull_reviews(self, number: int) -> tuple[PullReview, ...]:
        """`gh pr view <n> --json reviews`: every review of the PR, oldest first (D21, `github.md:45`)."""
        ...

    def post_check_run(self, name: str, sha: str, external_id: str, title: str, summary: str) -> None:
        """`gh api repos/<r>/check-runs --method POST --input -`: the gate's pass mark before a merge."""
        ...

    def ready_pr(self, number: int) -> None:
        """`gh pr ready <n>`: mark a draft ready before its merge, since GitHub refuses a draft."""
        ...

    def draft_pr(self, number: int) -> None:
        """`gh pr ready <n> --undo`: turn the PR into a draft, so nobody can merge it until it is ready."""
        ...

    def merge_pr(self, number: int, sha: str, subject: str | None = None) -> None:
        """`gh pr merge <n> --squash --match-head-commit <sha>`, plus `--subject` when one is given.

        GitHub refuses when the head moved. The release target is the PR's own base: this call names none.
        """
        ...

    def check_runs(self, sha: str) -> tuple[CheckRun, ...]:
        """`gh api repos/<r>/commits/<sha>/check-runs --paginate`: the Factory's CI checks of one SHA."""
        ...

    def repo_check_runs(self, sha: str) -> tuple[CheckRun, ...]:
        """The runs of the repo's own GitHub Actions workflows at one SHA, which no gate reads."""
        ...

    def other_check_runs(self, sha: str) -> tuple[CheckRun, ...]:
        """The runs of every app that is neither the Factory nor GitHub Actions, such as an outside CI."""
        ...

    def pull_for_commit(self, sha: str, base: str = STAGING_BRANCH) -> int | None:
        """`gh api repos/<r>/commits/<sha>/pulls`: the PR the commit came from into `base`; None when none.

        `base` is the branch the PR merged into. The readiness grade reads `staging`; a Setup Story reads
        `main`, because its PR never targets `staging`.
        """
        ...

    def merged_pulls_for_commit(self, sha: str, base: str = STAGING_BRANCH) -> tuple[int, ...]:
        """Every merged PR the commit came from into `base`, so a caller checks each for attribution."""
        ...

    def find_review(self, number: int, sha: str, body: str) -> Review | None:
        """The Factory's own review of `sha` whose body is `body`, so a retried verdict posts no second.

        A review of `sha` by the Factory bot whose body differs is `CF104`: one verdict stands per PR and
        SHA. A review with no body is a reply and no verdict, so it is skipped. A review by anyone else at
        that SHA is ignored.
        """
        ...

    def pull_comment_bodies(self, number: int) -> tuple[tuple[str, str], ...]:
        """`gh api repos/<r>/issues/<n>/comments --paginate`: each PR comment's author and body."""
        ...

    def pull_inline_comments(self, number: int) -> tuple[IssueComment, ...]:
        """`gh api repos/<r>/pulls/<n>/comments --paginate`: every inline review comment of the PR.

        Each entry carries the author, `created_at`, the `#discussion_r<id>` permalink and the body, so
        the watch can report one item per comment and start its cursor at "now".
        """
        ...

    def review_comments(
        self, number: int, review_id: int
    ) -> tuple[tuple[int | None, str, int | None, str], ...]:
        """`gh api repos/<r>/pulls/<n>/reviews/<id>/comments --paginate`: one review's inline comments.

        Each entry is `(id, path, line, body)`; the id is the thread a reply names, and it is None when
        GitHub names no readable one, so the anchor still reaches the caller. `line` is None only when
        GitHub names no line at all, because an outdated comment reports `original_line` and the adapter
        reads that instead.
        """
        ...

    def review_threads(self, number: int) -> tuple[ReviewThread, ...]:
        """`gh api graphql --paginate`: every inline thread and every comment of the PR, with its state."""
        ...

    def resolve_thread(self, node_id: str) -> None:
        """`gh api graphql` `resolveReviewThread`: resolving a resolved thread is harmless."""
        ...

    def hide_comment(self, node_id: str) -> None:
        """`gh api graphql` `minimizeComment`, reason `RESOLVED`: hiding a hidden comment is harmless."""
        ...

    def bot_login(self) -> str:
        """The Factory App's bot login (`<slug>[bot]`), the author of every comment it posts."""
        ...

    def create_review(self, number: int, review: NewReview) -> Review:
        """`gh api repos/<r>/pulls/<n>/reviews --method POST --input -`, always event `COMMENT`.

        A refusal of an inline comment raises `ReviewLineRefused`; every other refusal is `CF502`.
        """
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
