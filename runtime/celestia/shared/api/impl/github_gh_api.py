import html
import json
import logging
import os
import re
import subprocess
import threading
import time
import urllib.parse
from collections.abc import Callable, Mapping
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.apis.github_api import ReviewLineRefused
from celestia.shared.domain.constants.branches import SETUP_BRANCH_PREFIX, STAGING_BRANCH
from celestia.shared.domain.constants.labels import MANUAL_LABEL
from celestia.shared.domain.constants.timings import (
    GITHUB_CALL_TIMEOUT,
    GITHUB_RATE_LIMIT_WAIT,
    GITHUB_WRITE_INTERVAL,
)
from celestia.shared.domain.rules.github_watch import FACTORY_MARKER, ISSUE_EXCERPT_LIMIT
from celestia.shared.domain.rules.pr_grade import BRONZE, GOLD, SILVER
from celestia.shared.domain.rules.quality_contract import CHECK_NAME_ROOTS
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
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

_HTTP_STATUS = re.compile(r"HTTP (\d{3})")
_RETRY_AFTER = re.compile(r"retry-after:\s*(\d+)", re.IGNORECASE)
_RATE_LIMIT = re.compile(r"rate limit", re.IGNORECASE)
_ISSUE_COMMENT_ID = re.compile(r"#issuecomment-(\d+)")
_URL_NUMBER = re.compile(r"/(\d+)/?$")
# The app slug of every GitHub Actions job, the repo's own and the Factory's transport runs alike.
ACTIONS_APP = "github-actions"

# `gh label create --force` without a color picks a new random one on each call.
GRADE_LABEL_COLORS = {GOLD: "D4AF37", SILVER: "C0C0C0", BRONZE: "CD7F32"}
MANUAL_LABEL_COLOR = "1D76DB"
CATEGORY_LABEL_COLORS = {
    "Factory Enhancement": "5319E7",
    "Plan": "0E8A16",
    "Memory Update": "BFD4F2",
    "Implement": "D93F0B",
    "Design": "D4C5F9",
    "Retrospective": "FBCA04",
}

_COMMENT_FIELDS = "fullDatabaseId url createdAt body author{login __typename}"
_PULL_QUERY = (
    "query($owner:String!,$name:String!,$number:Int!,$endCursor:String){repository(owner:$owner,name:$name)"
    "{pullRequest(number:$number){%s(first:100,after:$endCursor){pageInfo{hasNextPage endCursor} nodes{%s}}}}}"
)
REVIEW_THREADS_QUERY = _PULL_QUERY % (
    "reviewThreads",
    (
        f"id isResolved first:comments(first:1){{nodes{{{_COMMENT_FIELDS}}}}} "
        f"last:comments(last:1){{nodes{{{_COMMENT_FIELDS}}}}}"
    ),
)
PULL_COMMENTS_QUERY = _PULL_QUERY % ("comments", f"id isMinimized {_COMMENT_FIELDS}")
RESOLVE_THREAD = "mutation($id:ID!){resolveReviewThread(input:{threadId:$id}){thread{isResolved}}}"
HIDE_COMMENT = (
    "mutation($id:ID!){minimizeComment(input:{subjectId:$id,classifier:RESOLVED})"
    "{minimizedComment{isMinimized}}}"
)

type Run = Callable[..., subprocess.CompletedProcess[str]]

logger = logging.getLogger(__name__)


class GitHubGhApi:
    """`gh` as the runner calls it (D22): the App token in `GH_TOKEN`, the Factory `GH_CONFIG_DIR`, and every
    body on stdin, so no quote or long text travels in argv.

    A `401` renews the token and runs the call once more; a rate limit waits at most 60 s inside the call,
    then answers `CF501`; any other refusal is `CF502` with GitHub's message; a timeout or a network error
    is `CF501`, and the caller's retry is safe because the lookup finds the write that went through.

    A board call the App may not make answers `HTTP 403`, which is not a rate limit: it runs once more
    with the board PAT, when the User put one in the keychain (AD-14).
    """

    def __init__(
        self,
        repo: GitHubRepo,
        config_dir: Path,
        token: AppTokenApi,
        renew: Callable[[], None],
        run: Run = subprocess.run,
        environment: Mapping[str, str] = os.environ,
        monotonic: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
        board_token: Callable[[], str | None] = lambda: None,
    ) -> None:
        self._repo = repo
        self._config_dir = config_dir
        self._token = token
        self._renew = renew
        self._run = run
        # Read only when a board write is refused; a missing item is no fault, a stale one is not hidden.
        self._board_token = board_token
        # An inherited `GH_*` variable would point a Factory call at the User's own login (D22).
        self._base_environment = {
            name: value
            for name, value in environment.items()
            if not name.startswith("GH_") and name != "NO_COLOR"
        }
        self._monotonic = monotonic
        self._sleep = sleep
        self._gate = threading.Lock()
        self._last_write: float | None = None

    def create_label(self, name: str) -> None:
        self._call(["label", "create", name, "--force"], None, write=True)

    def find_pr(self, branch: str) -> PullRequest | None:
        answer = self._json(["pr", "list", "--head", branch, "--state", "open", "--json", "number,url"])
        for entry in answer:
            return PullRequest(_integer(entry, "number"), _text(entry, "url"))
        return None

    def merged_pulls(self, branch: str) -> tuple[MergedPull, ...]:
        fields = "number,url,body,isCrossRepository"
        answer = self._json(["pr", "list", "--head", branch, "--state", "merged", "--json", fields])
        # `--head` matches by name, so a fork's branch of the same name is listed too.
        return tuple(
            MergedPull(_integer(entry, "number"), _text(entry, "url"), _body(entry))
            for entry in answer
            if entry.get("isCrossRepository") is False
        )

    def open_pr(self, request: NewPullRequest) -> PullRequest:
        arguments = [
            "pr",
            "create",
            "--head",
            request.branch,
            "--base",
            request.base,
            "--title",
            request.title,
            "--body-file",
            "-",
        ]
        if request.draft:
            arguments += ["--draft"]
        if request.assignee is not None:
            arguments += ["--assignee", request.assignee]
        url = self._call(arguments, request.body, write=True).strip()
        return PullRequest(_url_number(url), url)

    def find_comment(self, number: int, key: str, review_thread: bool) -> Comment | None:
        if review_thread:
            for entry in self._documents(
                ["api", f"repos/{self._repo}/pulls/{number}/comments", "--paginate"]
            ):
                if key in _body(entry):
                    return Comment(_integer(entry, "id"), _text(entry, "html_url"))
            return None
        answer = self._json(["issue", "view", str(number), "--json", "comments"])
        for entry in answer.get("comments", []):
            if key in _body(entry):
                url = _text(entry, "url")
                return Comment(_comment_number(url), url)
        return None

    def comment(self, number: int, body: str, in_reply_to: int | None = None) -> Comment:
        if in_reply_to is None:
            url = self._call(["issue", "comment", str(number), "--body-file", "-"], body, write=True).strip()
            return Comment(_comment_number(url), url)
        answer = self._json(
            [
                "api",
                f"repos/{self._repo}/pulls/{number}/comments/{in_reply_to}/replies",
                "--method",
                "POST",
                "--input",
                "-",
            ],
            body=json.dumps({"body": body}),
            write=True,
        )
        return Comment(_integer(answer, "id"), _text(answer, "html_url"))

    def edit_comment(self, comment_id: int, body: str) -> Comment:
        answer = self._json(
            [
                "api",
                f"repos/{self._repo}/issues/comments/{comment_id}",
                "--method",
                "PATCH",
                "--input",
                "-",
            ],
            body=json.dumps({"body": body}),
            write=True,
        )
        return Comment(_integer(answer, "id"), _text(answer, "html_url"))

    def set_grade_label(self, number: int, grade: str) -> None:
        """`gh pr edit` refuses a label the repository does not have, so each grade label is made sure first."""
        for name, color in GRADE_LABEL_COLORS.items():
            self._call(["label", "create", name, "--color", color, "--force"], None, write=True)
        arguments = ["pr", "edit", str(number), "--add-label", grade]
        for name in GRADE_LABEL_COLORS:
            if name != grade:
                arguments += ["--remove-label", name]
        self._call(arguments, None, write=True)

    def add_category_label(self, number: int, category: str) -> None:
        self._add_label(number, category, CATEGORY_LABEL_COLORS[category])

    def add_manual_label(self, number: int) -> None:
        self._add_label(number, MANUAL_LABEL, MANUAL_LABEL_COLOR)

    def _add_label(self, number: int, name: str, color: str) -> None:
        self._call(["label", "create", name, "--color", color, "--force"], None, write=True)
        self._call(["pr", "edit", str(number), "--add-label", name], None, write=True)

    def find_issue(self, key: str) -> Issue | None:
        slug = self._token.identity().slug
        answer = self._json(
            ["issue", "list", "--app", slug, "--state", "all", "--limit", "50", "--json", "number,url,body"]
        )
        for entry in answer:
            if key in _body(entry):
                return Issue(_integer(entry, "number"), _text(entry, "url"))
        return None

    def open_issue(self, request: NewIssue) -> Issue:
        arguments = ["issue", "create", "--title", request.title, "--body-file", "-"]
        for label in request.labels:
            arguments += ["--label", label]
        if request.assignee is not None:
            arguments += ["--assignee", request.assignee]
        url = self._call(arguments, request.body, write=True).strip()
        return Issue(_url_number(url), url)

    def close_issue(self, number: int) -> None:
        self._call(["issue", "close", str(number), "--reason", "completed"], None, write=True)

    def edit_issue(self, number: int, body: str) -> None:
        self._call(["issue", "edit", str(number), "--body-file", "-"], body, write=True)

    def issue_comments(self, number: int) -> tuple[IssueComment, ...]:
        answer = self._json(["issue", "view", str(number), "--json", "comments"])
        return tuple(
            IssueComment(
                _comment_number(_text(entry, "url")),
                _login(entry),
                _moment(entry, "createdAt"),
                _text(entry, "url"),
                _body(entry),
            )
            for entry in answer.get("comments", [])
        )

    def issue_state(self, number: int) -> str:
        answer = self._json(["issue", "view", str(number), "--json", "state"])
        return _text(answer, "state").upper()

    def user_issues(self, login: str) -> tuple[UserIssue, ...]:
        """`gh issue list --author <login> --state open`; an entry without a readable field is skipped.

        Every issue the User filed comes back, a Factory-marked one included: the watch's cursor must
        count it, and the rule drops it from the DM's items.
        """
        answer = self._json(
            [
                "issue",
                "list",
                "--author",
                login,
                "--state",
                "open",
                "--limit",
                "50",
                "--json",
                "number,url,title,createdAt,body",
            ]
        )
        issues: list[UserIssue] = []
        for entry in answer if isinstance(answer, list) else []:
            body = _body(entry)
            try:
                issues.append(
                    UserIssue(
                        _integer(entry, "number"),
                        _text(entry, "url"),
                        _text(entry, "title"),
                        _moment(entry, "createdAt"),
                        _excerpt(body),
                        FACTORY_MARKER in body,
                        body,
                    )
                )
            except FactoryError:
                continue
        return tuple(issues)

    def read_pr(self, number: int) -> PullRequestState:
        answer = self._json(
            [
                "pr",
                "view",
                str(number),
                "--json",
                "number,url,headRefOid,headRefName,state,mergedAt,baseRefName,title,isDraft,labels,body,author",
            ]
        )
        merged_at = answer.get("mergedAt") if isinstance(answer, dict) else None
        return PullRequestState(
            _integer(answer, "number"),
            _text(answer, "url"),
            _text(answer, "headRefOid"),
            _text(answer, "headRefName"),
            _text(answer, "baseRefName"),
            _text(answer, "state"),
            merged_at if isinstance(merged_at, str) and merged_at else None,
            _text(answer, "title"),
            answer.get("isDraft") is True if isinstance(answer, dict) else False,
            tuple(_text(label, "name") for label in answer.get("labels", [])),
            _body(answer),
            isinstance(answer, dict) and (answer.get("author") or {}).get("login") == self._app_author(),
        )

    def open_pulls(self) -> tuple[OpenPull, ...]:
        fields = "number,headRefName,headRefOid,baseRefName,labels,author,isCrossRepository,isDraft,assignees"
        answer = self._json(["pr", "list", "--state", "open", "--limit", "100", "--json", fields])
        factory = self._app_author()
        return tuple(
            OpenPull(
                _integer(entry, "number"),
                _text(entry, "headRefName"),
                _text(entry, "baseRefName"),
                tuple(_text(label, "name") for label in entry.get("labels", [])),
                _login(entry) == factory and entry.get("isCrossRepository") is False,
                entry.get("isDraft") is True,
                tuple(_text(assignee, "login") for assignee in entry.get("assignees", [])),
                _text(entry, "headRefOid"),
            )
            for entry in answer
        )

    def _app_author(self) -> str:
        """The Factory as a PR's author: `gh pr` names an App `app/<slug>`, where a comment has the bare slug."""
        return f"app/{self._token.identity().slug}"

    def pull_paths(self, number: int) -> tuple[str, ...]:
        paths: list[str] = []
        for entry in self._documents(["api", f"repos/{self._repo}/pulls/{number}/files", "--paginate"]):
            paths.append(_text(entry, "filename"))
            if "previous_filename" in entry:
                paths.append(_text(entry, "previous_filename"))
        return tuple(paths)

    def main_sha(self, main_branch: MainBranch) -> str:
        # A `/` in the branch name would split the path, so it is quoted with the rest of the name.
        branch = urllib.parse.quote(main_branch.name, safe="")
        return _text(self._json(["api", f"repos/{self._repo}/commits/{branch}"]), "sha")

    def pull_comments(self, number: int) -> tuple[IssueComment, ...]:
        answer = self._json(["pr", "view", str(number), "--json", "comments"])
        return tuple(
            IssueComment(
                _comment_number(_text(entry, "url")),
                _login(entry),
                _moment(entry, "createdAt"),
                _text(entry, "url"),
                _body(entry),
            )
            for entry in answer.get("comments", [])
        )

    def pull_reviews(self, number: int) -> tuple[PullReview, ...]:
        """`gh api .../pulls/<n>/reviews --paginate`; an entry without a readable id, author, state or time is dropped.

        The node id keys the item, as the old `gh pr view --json reviews` read did, so an upgrade writes no
        duplicate. The numeric id is kept for the inline-comment read. `submitted_at` may be null while a
        pending review waits; that review is no answer yet.
        """
        pull_url = f"https://github.com/{self._repo}/pull/{number}"
        reviews: list[PullReview] = []
        for entry in self._documents(["api", f"repos/{self._repo}/pulls/{number}/reviews", "--paginate"]):
            try:
                reviews.append(
                    PullReview(
                        _text(entry, "node_id"),
                        _text(entry.get("user") if isinstance(entry, dict) else None, "login"),
                        _text(entry, "state"),
                        _moment(entry, "submitted_at"),
                        pull_url,
                        _body(entry),
                        numeric_id=_integer(entry, "id"),
                    )
                )
            except FactoryError:
                continue
        return tuple(reviews)

    def post_check_run(self, name: str, sha: str, external_id: str, title: str, summary: str) -> None:
        document = {
            "name": name,
            "head_sha": sha,
            "status": "completed",
            "conclusion": "success",
            "external_id": external_id,
            "output": {"title": title, "summary": summary},
        }
        self._json(
            ["api", f"repos/{self._repo}/check-runs", "--method", "POST", "--input", "-"],
            body=json.dumps(document),
            write=True,
        )

    def ready_pr(self, number: int) -> None:
        """`gh pr ready`: a draft PR is marked ready before its merge, since GitHub refuses a draft."""
        self._call(["pr", "ready", str(number)], None, write=True)

    def draft_pr(self, number: int) -> None:
        """`gh pr ready --undo`: a PR that is a draft already stays one, so a retry is safe."""
        self._call(["pr", "ready", str(number), "--undo"], None, write=True)

    def assign(self, number: int, login: str) -> None:
        """`gh pr edit --add-assignee`: adding the same assignee twice is harmless, so a retry is safe."""
        self._call(["pr", "edit", str(number), "--add-assignee", login], None, write=True)

    def unassign(self, number: int, login: str) -> None:
        self._call(["pr", "edit", str(number), "--remove-assignee", login], None, write=True)

    def close_pr(self, number: int) -> None:
        self._call(["pr", "close", str(number)], None, write=True)

    def merge_pr(self, number: int, sha: str, subject: str | None = None) -> None:
        """`--subject` names the Story id, so the retrospective matches the squash commit to it.

        No base: GitHub merges into the PR's own base, which the Story path checked to be `staging`.
        """
        arguments = ["pr", "merge", str(number), "--squash", "--match-head-commit", sha]
        if subject is not None:
            arguments += ["--subject", subject]
        self._call(arguments, None, write=True)

    def check_runs(self, sha: str) -> tuple[CheckRun, ...]:
        """The Factory's runs, however GitHub attributes them: its App, or the `GITHUB_TOKEN` transport."""
        slug = self._token.identity().slug
        return self._check_runs(sha, lambda run: _factory_run(run, slug))

    def repo_check_runs(self, sha: str) -> tuple[CheckRun, ...]:
        """The jobs of the repo's own workflows; a foreign app's run stays out, since its name proves nothing."""
        slug = self._token.identity().slug
        return self._check_runs(
            sha, lambda run: _app_slug(run) == ACTIONS_APP and not _factory_run(run, slug)
        )

    def other_check_runs(self, sha: str) -> tuple[CheckRun, ...]:
        """The runs of every other app, such as an outside CI: a red one still stops a merge."""
        slug = self._token.identity().slug
        return self._check_runs(
            sha, lambda run: _app_slug(run) != ACTIONS_APP and not _factory_run(run, slug)
        )

    def _check_runs(self, sha: str, kept: Callable[[Any], bool]) -> tuple[CheckRun, ...]:
        pages = self._documents(["api", f"repos/{self._repo}/commits/{sha}/check-runs", "--paginate"])
        return tuple(
            CheckRun(
                _text(run, "name"),
                _text(run, "status"),
                _conclusion(run),
                _optional_integer(run, "id"),
                _check_summary(run),
            )
            for page in pages
            for run in (page.get("check_runs", []) if isinstance(page, dict) else [])
            if kept(run)
        )

    def pull_for_commit(self, sha: str, base: str = STAGING_BRANCH) -> int | None:
        """The one PR a merged commit came from, into `base`, chosen for the readiness grade.

        The list also holds open and release PRs, so a merge time and the base branch pick the entry; a
        commit with more than one merged PR answers the newest merge, and a Setup PR when one names it.
        """
        merged: list[tuple[datetime, int, bool]] = []
        for entry in self._commit_pulls(sha):
            moment, number, setup = _merged_into(entry, base)
            if moment is not None and number is not None:
                merged.append((moment, number, setup))
        setup_merges = [item for item in merged if item[2]]
        candidates = setup_merges or merged
        return max(candidates, key=lambda item: item[0])[1] if candidates else None

    def merged_pulls_for_commit(self, sha: str, base: str = STAGING_BRANCH) -> tuple[int, ...]:
        """Every merged PR a commit came from, into `base`; a sync push lists none, and a 404 is none."""
        found: list[int] = []
        for entry in self._commit_pulls(sha):
            moment, number, _ = _merged_into(entry, base)
            if moment is not None and number is not None:
                found.append(number)
        return tuple(found)

    def _commit_pulls(self, sha: str) -> list[Any]:
        """The pulls GitHub associates with one commit; a 404 answers none."""
        try:
            answer = self._json(["api", f"repos/{self._repo}/commits/{sha}/pulls"])
        except FactoryError as error:
            if error.error_code is ErrorCode.GITHUB_REJECTED and _not_found(error.message):
                return []
            raise
        return answer if isinstance(answer, list) else []

    def find_review(self, number: int, sha: str, body: str) -> Review | None:
        """Only the Factory bot's own review of `sha` is ours; a human or Copilot review is ignored.

        GitHub also keeps a review with no body for each reply in a thread. A verdict always has a body, so
        a review without one is no verdict.
        """
        answered = self._documents(["api", f"repos/{self._repo}/pulls/{number}/reviews", "--paginate"])
        ours = self._token.identity().author_name
        on_sha = [
            entry
            for entry in answered
            if isinstance(entry, dict)
            and entry.get("commit_id") == sha
            and _user_login(entry) == ours
            and _body(entry).strip()
        ]
        for entry in on_sha:
            if _body(entry).strip() == body.strip():
                return Review(_integer(entry, "id"), _text(entry, "html_url"))
        if on_sha:
            raise FactoryError(
                ErrorCode.REQUEST_ID_REUSED,
                f"sha: a review of {sha} on PR {number} already holds another verdict; "
                "one verdict stands per PR and SHA",
            )
        return None

    def pull_comment_bodies(self, number: int) -> tuple[tuple[str, str], ...]:
        """REST answers `user.login`, not `author.login`, so this read uses the REST shape."""
        pages = self._documents(["api", f"repos/{self._repo}/issues/{number}/comments", "--paginate"])
        return tuple((_user_login(entry), _body(entry)) for entry in pages)

    def review_comments(
        self, number: int, review_id: int
    ) -> tuple[tuple[int | None, str, int | None, str], ...]:
        """An outdated comment reports `line: null`; `original_line` keeps where it was.

        A comment GitHub answers with no readable id still yields its anchor, with the id absent.
        """
        pages = self._documents(
            ["api", f"repos/{self._repo}/pulls/{number}/reviews/{review_id}/comments", "--paginate"]
        )
        return tuple(
            (_optional_integer(entry, "id"), _text(entry, "path"), _anchor_line(entry), _body(entry))
            for entry in pages
            if isinstance(entry, dict)
        )

    def pull_inline_comments(self, number: int) -> tuple[IssueComment, ...]:
        """`gh api repos/<r>/pulls/<n>/comments --paginate`: the PR's inline review comments.

        Each comment carries the User, its time, its `#discussion_r<id>` permalink and its body, so the
        watch can key one item per comment and start its cursor at "now". A malformed page raises
        `ValueError` from the JSON read; the caller treats that as a failed read and retries.
        """
        comments: list[IssueComment] = []
        for entry in self._documents(["api", f"repos/{self._repo}/pulls/{number}/comments", "--paginate"]):
            try:
                comments.append(
                    IssueComment(
                        _integer(entry, "id"),
                        _text(entry.get("user") if isinstance(entry, dict) else None, "login"),
                        _moment(entry, "created_at"),
                        _text(entry, "html_url"),
                        _body(entry),
                        _optional_integer(entry, "pull_request_review_id"),
                    )
                )
            except FactoryError:
                continue
        return tuple(comments)

    def review_threads(self, number: int) -> tuple[ReviewThread, ...]:
        """Only GraphQL names the state of a thread. A page holds one document, so two reads page on their own."""
        try:
            threads = [
                ReviewThread(
                    _text(node, "id"),
                    True,
                    bool(node["isResolved"]),
                    _graphql_comment(node["first"]["nodes"][0]),
                    _graphql_comment(node["last"]["nodes"][0]),
                )
                for node in self._graphql_nodes(REVIEW_THREADS_QUERY, "reviewThreads", number)
                if node["first"]["nodes"]
            ]
            for node in self._graphql_nodes(PULL_COMMENTS_QUERY, "comments", number):
                comment = _graphql_comment(node)
                threads.append(
                    ReviewThread(_text(node, "id"), False, bool(node["isMinimized"]), comment, comment)
                )
        except KeyError, TypeError, ValueError:
            raise FactoryError(
                ErrorCode.GITHUB_REJECTED, f"gh api graphql answered no readable comments of PR {number}"
            ) from None
        return tuple(threads)

    def resolve_thread(self, node_id: str) -> None:
        self._call(
            ["api", "graphql", "-f", f"query={RESOLVE_THREAD}", "-f", f"id={node_id}"], None, write=True
        )

    def hide_comment(self, node_id: str) -> None:
        self._call(["api", "graphql", "-f", f"query={HIDE_COMMENT}", "-f", f"id={node_id}"], None, write=True)

    def _graphql_nodes(self, query: str, connection: str, number: int) -> list[dict[str, Any]]:
        """Every node of one connection of the PR, over all its pages."""
        owner, name = str(self._repo).split("/")
        arguments = ["api", "graphql", "--paginate", "-f", f"query={query}"]
        arguments += ["-f", f"owner={owner}", "-f", f"name={name}", "-F", f"number={number}"]
        return [
            node
            for page in self._documents(arguments)
            for node in page["data"]["repository"]["pullRequest"][connection]["nodes"]
        ]

    def bot_login(self) -> str:
        return self._token.identity().author_name

    def create_review(self, number: int, review: NewReview) -> Review:
        """`422` demotes a review only when it carried inline comments; a review without them is `CF502`."""
        document = {
            "commit_id": review.commit_id,
            "body": review.body,
            "event": "COMMENT",
            "comments": [
                {"path": comment.path, "line": comment.line, "side": "RIGHT", "body": comment.body}
                for comment in review.comments
            ],
        }
        try:
            answer = self._json(
                ["api", f"repos/{self._repo}/pulls/{number}/reviews", "--method", "POST", "--input", "-"],
                body=json.dumps(document),
                write=True,
            )
        except FactoryError as refused:
            if not review.comments or not _validation_refused(refused):
                raise
            raise ReviewLineRefused(refused.message) from None
        return Review(_integer(answer, "id"), _text(answer, "html_url"))

    def issue_author(self, number: int) -> str:
        return _login(self._json(["issue", "view", str(number), "--json", "author"]))

    def board_read(self, owner: str, number: int) -> BoardProject:
        project = self._json(
            ["project", "view", str(number), "--owner", owner, "--format", "json"], board=True
        )
        listed = self._json(
            ["project", "field-list", str(number), "--owner", owner, "--format", "json"], board=True
        )
        return BoardProject(
            _text(project, "id"),
            tuple(_board_field(entry) for entry in _listed(listed, "fields")),
        )

    def board_create_field(self, owner: str, number: int, name: str, data_type: str) -> BoardField:
        answer = self._json(
            [
                "project",
                "field-create",
                str(number),
                "--owner",
                owner,
                "--name",
                name,
                "--data-type",
                data_type,
                "--format",
                "json",
            ],
            write=True,
            board=True,
        )
        return BoardField(name, _created_id(answer), {})

    def board_add_item(self, owner: str, number: int, issue: int) -> str:
        answer = self._json(
            [
                "project",
                "item-add",
                str(number),
                "--owner",
                owner,
                "--url",
                f"https://github.com/{self._repo}/issues/{issue}",
                "--format",
                "json",
            ],
            write=True,
            board=True,
        )
        return _created_id(answer)

    def board_set(self, item: str, project_id: str, field_id: str, value: str | int) -> None:
        flag, text = ("--number", str(value)) if isinstance(value, int) else ("--text", value)
        self._board_edit(item, project_id, field_id, flag, text)

    def board_set_single_select(self, item: str, project_id: str, field_id: str, option_id: str) -> None:
        self._board_edit(item, project_id, field_id, "--single-select-option-id", option_id)

    def _board_edit(self, item: str, project_id: str, field_id: str, flag: str, value: str) -> None:
        """`gh project item-edit` with the one flag the field's kind takes; setting twice is harmless."""
        self._call(
            [
                "project",
                "item-edit",
                "--id",
                item,
                "--project-id",
                project_id,
                "--field-id",
                field_id,
                flag,
                value,
            ],
            None,
            write=True,
            board=True,
        )

    def _json(
        self, arguments: list[str], body: str | None = None, write: bool = False, board: bool = False
    ) -> Any:
        """One `gh` answer read as JSON; a write is paced, a lookup is not."""
        output = self._call(arguments, body, write=write, board=board)
        try:
            return json.loads(output)
        except ValueError:
            raise FactoryError(
                ErrorCode.GITHUB_REJECTED, f"gh {arguments[0]} answered no JSON; the runner log has it"
            ) from None

    def _documents(self, arguments: list[str]) -> list[Any]:
        """`gh api --paginate` prints one JSON document per page; every list entry is one actor."""
        output = self._call(arguments, None, write=False)
        decoder = json.JSONDecoder()
        documents: list[Any] = []
        index = 0
        while index < len(output):
            while index < len(output) and output[index].isspace():
                index += 1
            if index >= len(output):
                break
            document, index = decoder.raw_decode(output, index)
            documents.extend(document if isinstance(document, list) else [document])
        return documents

    def _call(self, arguments: list[str], body: str | None, write: bool, board: bool = False) -> str:
        """One `gh` command, with the three retries `github.md` names: a refused token once, a rate
        limit once, and a board call the App may not make once with the board PAT."""
        renewed = False
        waited = False
        pat: str | None = None
        while True:
            completed = self._attempt(arguments, body, write, pat)
            if completed.returncode == 0:
                return completed.stdout
            error = completed.stderr.strip()
            if _token_refused(completed.returncode, error) and not renewed:
                logger.warning("gh %s refused the App token; renewing it once", arguments[0])
                self._renew()
                renewed = True
                continue
            if board and pat is None and _permission_refused(error):
                pat = self._board_token()
                if pat is not None:
                    logger.warning("gh %s is not the App's to make; trying the board PAT once", arguments[0])
                    continue
            wait = _rate_limit_wait(error)
            if wait is not None and not waited:
                waited = True
                self._sleep(min(wait, GITHUB_RATE_LIMIT_WAIT.total_seconds()))
                continue
            raise _answer_failure(arguments, completed.returncode, error)

    def _attempt(
        self, arguments: list[str], body: str | None, write: bool, token: str | None = None
    ) -> subprocess.CompletedProcess[str]:
        """One run; a write holds the runner-wide gate, so GitHub receives one at a time, one per second."""
        if not write:
            return self._spawn(arguments, body, token)
        with self._gate:
            self._pace()
            return self._spawn(arguments, body, token)

    def _pace(self) -> None:
        now = self._monotonic()
        if self._last_write is not None:
            wait = GITHUB_WRITE_INTERVAL.total_seconds() - (now - self._last_write)
            if wait > 0:
                self._sleep(wait)
        self._last_write = self._monotonic()

    def _spawn(
        self, arguments: list[str], body: str | None, token: str | None = None
    ) -> subprocess.CompletedProcess[str]:
        argv = ["gh", *arguments]
        # A project command belongs to an owner, not to a repository, so it takes no `--repo` (github.md).
        if arguments[0] not in ("api", "project"):
            argv += ["--repo", str(self._repo)]
        try:
            return self._run(
                argv,
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                input=body,
                env=self._environment(token),
                timeout=GITHUB_CALL_TIMEOUT.total_seconds(),
                check=False,
            )
        except subprocess.TimeoutExpired:
            raise FactoryError(ErrorCode.GITHUB_UNAVAILABLE, f"gh {arguments[0]} timed out") from None
        except OSError as error:
            raise FactoryError(ErrorCode.GITHUB_UNAVAILABLE, f"gh {arguments[0]}: {error}") from None

    def _environment(self, token: str | None) -> dict[str, str]:
        """The token, the Factory `gh` config and no prompt; the token stays out of argv (AD-14, D22)."""
        return {
            **self._base_environment,
            "GH_TOKEN": self._token.current() if token is None else token,
            "GH_CONFIG_DIR": str(self._config_dir),
            "GH_PROMPT_DISABLED": "1",
            "GH_NO_UPDATE_NOTIFIER": "1",
            "NO_COLOR": "1",
        }


def _token_refused(returncode: int, error: str) -> bool:
    """`gh` exits 4 when the token is missing or refused, and reports it as `HTTP 401`."""
    return returncode == 4 or "HTTP 401" in error


def _rate_limit_wait(error: str) -> float | None:
    """The wait `retry-after` names for a rate limit; None when the answer is no rate limit."""
    status = _HTTP_STATUS.search(error)
    if status is None or status.group(1) not in ("403", "429"):
        return None
    retry_after = _RETRY_AFTER.search(error)
    if retry_after is None and not _RATE_LIMIT.search(error):
        return None
    return float(retry_after.group(1)) if retry_after is not None else GITHUB_RATE_LIMIT_WAIT.total_seconds()


def _answer_failure(arguments: list[str], returncode: int, error: str) -> FactoryError:
    """A timeout and a GitHub fault may answer later (`CF501`); every other refusal is GitHub's (`CF502`)."""
    status = _HTTP_STATUS.search(error)
    if status is not None and status.group(1).startswith("5"):
        return FactoryError(ErrorCode.GITHUB_UNAVAILABLE, f"gh {arguments[0]}: {error}")
    # The one wait is spent: the Agent retries with the same request id, so the lookup finds the write.
    if _rate_limit_wait(error) is not None:
        return FactoryError(ErrorCode.GITHUB_UNAVAILABLE, f"gh {arguments[0]}: {error}")
    if not error:
        return FactoryError(
            ErrorCode.GITHUB_UNAVAILABLE, f"gh {arguments[0]} failed with exit code {returncode}"
        )
    return FactoryError(ErrorCode.GITHUB_REJECTED, f"gh {arguments[0]}: {error}")


def _not_found(error: str) -> bool:
    """`HTTP 404`: the object is absent or not visible, which one read treats as no answer."""
    status = _HTTP_STATUS.search(error)
    return status is not None and status.group(1) == "404"


def _validation_refused(refused: FactoryError) -> bool:
    """True for `HTTP 422` alone: a review is refused there only for a validation fault."""
    if refused.error_code is not ErrorCode.GITHUB_REJECTED:
        return False
    status = _HTTP_STATUS.search(refused.message)
    return status is not None and status.group(1) == "422"


def _permission_refused(error: str) -> bool:
    """A plain `403`: a permission the App lacks, which the board PAT may have. A rate limit is not one."""
    status = _HTTP_STATUS.search(error)
    return status is not None and status.group(1) == "403" and _rate_limit_wait(error) is None


def _body(entry: Any) -> str:
    return str(entry.get("body") or "") if isinstance(entry, dict) else ""


def _excerpt(body: str) -> str:
    """The head of an issue body on one line, cut so the DM's summary keeps room for the title."""
    return " ".join(body.split())[:ISSUE_EXCERPT_LIMIT]


def _integer(entry: Any, field: str) -> int:
    value = entry.get(field) if isinstance(entry, dict) else None
    if not isinstance(value, int) or isinstance(value, bool):
        raise FactoryError(ErrorCode.GITHUB_REJECTED, f"gh answered no readable {field}")
    return value


def _optional_integer(entry: Any, field: str) -> int | None:
    """The field when GitHub answered an integer, and None when it answered nothing readable."""
    value = entry.get(field) if isinstance(entry, dict) else None
    if isinstance(value, int) and not isinstance(value, bool):
        return value
    return None


def _text(entry: Any, field: str) -> str:
    value = entry.get(field) if isinstance(entry, dict) else None
    if not isinstance(value, str) or not value:
        raise FactoryError(ErrorCode.GITHUB_REJECTED, f"gh answered no readable {field}")
    return value


def _login(entry: Any) -> str:
    """`comments[].author.login`: the account that wrote the comment."""
    author = entry.get("author") if isinstance(entry, dict) else None
    return _text(author, "login")


def _graphql_comment(node: dict[str, Any]) -> IssueComment:
    """One comment as GraphQL answers it: the id is a string, and a deleted account has no author."""
    author = node.get("author") or {"login": "ghost"}
    login = _text(author, "login")
    return IssueComment(
        int(_text(node, "fullDatabaseId")),
        f"{login}[bot]" if author.get("__typename") == "Bot" else login,
        _moment(node, "createdAt"),
        _text(node, "url"),
        _body(node),
    )


def _anchor_line(entry: Any) -> int | None:
    """`line`, or `original_line` when the comment is outdated; None when GitHub names neither."""
    for field in ("line", "original_line"):
        value = entry.get(field) if isinstance(entry, dict) else None
        if isinstance(value, int) and not isinstance(value, bool):
            return value
    return None


def _app_slug(entry: Any) -> str:
    """`check_runs[].app.slug`: the App that posted a run, or `""` when GitHub names none."""
    app = entry.get("app") if isinstance(entry, dict) else None
    slug = app.get("slug") if isinstance(app, dict) else None
    return slug if isinstance(slug, str) else ""


def _factory_run(run: Any, slug: str) -> bool:
    """The Factory App's runs, and the `github-actions` transport's runs of the Factory's own checks.

    The name is not proof for any other app: a foreign app can post a green `factory-quality/...` run, so
    the fallback names the transport. The name must be a root, or a root followed by `/`.
    """
    app = _app_slug(run)
    if app == slug:
        return True
    if app != ACTIONS_APP:
        return False
    name = run.get("name") if isinstance(run, dict) else None
    return isinstance(name, str) and any(
        name == root or name.startswith(f"{root}/") for root in CHECK_NAME_ROOTS
    )


def _merged_into(entry: Any, base: str) -> tuple[datetime | None, int | None, bool]:
    """One associated PR as `(merged_at, number, setup_head)`, only when it merged into `base`."""
    if not isinstance(entry, dict):
        return None, None, False
    base_entry = entry.get("base")
    ref = base_entry.get("ref") if isinstance(base_entry, dict) else None
    head = entry.get("head")
    head_ref = head.get("ref") if isinstance(head, dict) else None
    merged_at = entry.get("merged_at")
    number = _optional_integer(entry, "number")
    if ref != base or not isinstance(merged_at, str) or not merged_at or number is None:
        return None, None, False
    try:
        moment = datetime.fromisoformat(merged_at)
    except ValueError:
        return None, None, False
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=UTC)
    return moment, number, isinstance(head_ref, str) and head_ref.startswith(SETUP_BRANCH_PREFIX)


def _user_login(entry: Any) -> str:
    """`reviews[].user.login`; a review whose user GitHub does not name is not ours."""
    user = entry.get("user") if isinstance(entry, dict) else None
    login = user.get("login") if isinstance(user, dict) else None
    return login if isinstance(login, str) else ""


def _conclusion(run: Any) -> str | None:
    """`check_runs[].conclusion`: null while the run has not finished, which is not a failure."""
    value = run.get("conclusion") if isinstance(run, dict) else None
    return value if isinstance(value, str) and value else None


# The HTML a check summary writes, which the review prompt and the DM inbox must not carry. Only these
# names are tags: `<nil>` and `Vec<String>` are real output and stay.
_HTML_TAG = re.compile(
    r"</?(?:a|abbr|b|blockquote|br|code|del|details|div|em|h[1-6]|hr|i|iframe|img|ins|kbd|li|object|"
    r"ol|p|pre|s|script|span|strong|style|sub|summary|sup|svg|table|tbody|td|th|thead|tr|u|ul)\b[^<>]*>",
    re.IGNORECASE,
)


def _check_summary(run: Any) -> str | None:
    """`check_runs[].output.summary`, or its title when the summary is empty; None when it has neither.

    GitHub lets a check write HTML, and this text reaches the review prompt and the DM inbox. Entities are
    decoded first, so an escaped `&lt;script&gt;` becomes the tag it is, and only real tag names are then
    stripped; `<nil>` and `Vec<String>` stay as output.
    """
    output = run.get("output") if isinstance(run, dict) else None
    if not isinstance(output, dict):
        return None
    for field in ("summary", "title"):
        value = output.get(field)
        if isinstance(value, str) and value:
            return _HTML_TAG.sub("", html.unescape(value))
    return None


def _moment(entry: Any, field: str) -> datetime:
    """`comments[].createdAt`: an ISO-8601 time with its offset, as `gh --json` writes it."""
    value = entry.get(field) if isinstance(entry, dict) else None
    try:
        return datetime.fromisoformat(_text(entry, field))
    except ValueError:
        raise FactoryError(ErrorCode.GITHUB_REJECTED, f"gh answered no readable {field}: {value}") from None


def _url_number(url: str) -> int:
    """The PR or issue number at the end of the URL `gh pr create` and `gh issue create` print."""
    match = _URL_NUMBER.search(url)
    if match is None:
        raise FactoryError(ErrorCode.GITHUB_REJECTED, f"gh answered no readable object URL: {url}")
    return int(match.group(1))


def _comment_number(url: str) -> int:
    """The id in `…/issues/60#issuecomment-123`; `gh issue view` names a comment by this URL."""
    match = _ISSUE_COMMENT_ID.search(url)
    if match is None:
        raise FactoryError(ErrorCode.GITHUB_REJECTED, f"gh answered no readable comment URL: {url}")
    return int(match.group(1))


def _listed(answer: Any, field: str) -> list[Any]:
    """`gh project field-list` answers `{"fields": [...]}`; a document without the list names nothing."""
    entries = answer.get(field) if isinstance(answer, dict) else None
    if not isinstance(entries, list):
        raise FactoryError(ErrorCode.GITHUB_REJECTED, f"gh answered no readable {field}")
    return entries


def _board_field(entry: Any) -> BoardField:
    """One `field-list` entry: its name, its id and, for a single-select field, its option ids."""
    options = entry.get("options") if isinstance(entry, dict) else None
    return BoardField(
        _text(entry, "name"),
        _text(entry, "id"),
        {_text(option, "name"): _text(option, "id") for option in options if isinstance(option, dict)}
        if isinstance(options, list)
        else {},
    )


def _created_id(answer: Any) -> str:
    """`field-create` and `item-add` answer the new id, as a bare string or as a document holding it."""
    if isinstance(answer, str) and answer:
        return answer
    return _text(answer, "id")
