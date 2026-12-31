import json
import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest

from celestia.shared.api.impl.github_gh_api import GitHubGhApi
from celestia.shared.domain.apis.github_api import ReviewLineRefused
from celestia.shared.domain.constants.branches import STAGING_BRANCH
from celestia.shared.domain.constants.labels import CATEGORY_LABELS
from celestia.shared.domain.rules.github_watch import FACTORY_MARKER
from celestia.shared.domain.types.app_identity import AppIdentity
from celestia.shared.domain.types.github_objects import (
    MergedPull,
    NewIssue,
    NewPullRequest,
    NewReview,
    OpenPull,
    ReviewComment,
)
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

REPO = GitHubRepo("acme", "shop")
CONFIG_DIR = Path("/home/.celestia/acme-shop/gh")
PR_URL = "https://github.com/acme/shop/pull/42"
ISSUE_URL = "https://github.com/acme/shop/issues/60"
COMMENT_URL = "https://github.com/acme/shop/issues/60#issuecomment-1003"


class FakeRun:
    """Answers each call with the next (returncode, stdout, stderr) and records argv and options."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = []

    @property
    def argvs(self):
        return [argv for argv, _ in self.calls]

    def __call__(self, argv, **options):
        self.calls.append((list(argv), options))
        answer = self.answers.pop(0) if self.answers else (0, "", "")
        if isinstance(answer, BaseException):
            raise answer
        return subprocess.CompletedProcess(argv, *answer)


class FakeToken:
    def __init__(self):
        self.minted = 1
        self.renewals = 0

    def current(self):
        return f"token{self.minted}"

    def renew(self):
        self.renewals += 1
        self.minted += 1
        return f"token{self.minted}"

    def identity(self):
        return AppIdentity("celestia-factory", 4242)


class FakeClock:
    """Monotonic time the test moves; every sleep is recorded, so the pace is visible."""

    def __init__(self):
        self.now = 0.0
        self.slept = []

    def monotonic(self):
        return self.now

    def sleep(self, seconds):
        self.slept.append(seconds)
        self.now += seconds


def _target(mock_run, token=None, clock=None, board_token=None):
    token = token or FakeToken()
    clock = clock or FakeClock()
    return GitHubGhApi(
        REPO,
        CONFIG_DIR,
        token,
        token.renew,
        mock_run,
        environment={"PATH": "/usr/bin", "GH_TOKEN": "the-users-own", "GH_HOST": "ghe.example"},
        monotonic=clock.monotonic,
        sleep=clock.sleep,
        board_token=board_token or (lambda: None),
    )


def test_should_pass_the_token_the_factory_config_and_no_prompt_when_gh_runs():
    # Arrange
    mock_run = FakeRun((0, PR_URL, ""))
    target = _target(mock_run)

    # Act
    target.create_label("factory:story")

    # Assert
    [(_, options)] = mock_run.calls
    assert options["env"]["GH_TOKEN"] == "token1"
    assert options["env"]["GH_CONFIG_DIR"] == str(CONFIG_DIR)
    assert options["env"]["GH_PROMPT_DISABLED"] == "1"
    assert options["env"]["GH_NO_UPDATE_NOTIFIER"] == "1"
    assert options["env"]["NO_COLOR"] == "1"
    assert options["env"]["PATH"] == "/usr/bin"
    assert "GH_HOST" not in options["env"]
    assert options["timeout"] == 30
    assert all("token1" not in argument for argument in mock_run.argvs[0])


def test_should_name_the_repo_on_a_high_level_command_and_never_on_gh_api_when_both_run():
    # Arrange
    mock_run = FakeRun((0, PR_URL, ""), (0, json.dumps({"id": 1009, "html_url": PR_URL}), ""))
    target = _target(mock_run)

    # Act
    target.create_label("factory:story")
    target.comment(42, "body", in_reply_to=1001)

    # Assert
    assert mock_run.argvs[0][-2:] == ["--repo", "acme/shop"]
    assert "--repo" not in mock_run.argvs[1]
    assert mock_run.argvs[1][:3] == ["gh", "api", "repos/acme/shop/pulls/42/comments/1001/replies"]


def test_should_send_the_body_on_stdin_when_an_agent_write_runs():
    # Arrange
    mock_run = FakeRun((0, PR_URL, ""))
    target = _target(mock_run)

    # Act
    target.open_pr(NewPullRequest("plan/epic-2", "staging", "Plan", "**[Nahida · PO]**\n\ntext"))

    # Assert
    [(argv, options)] = mock_run.calls
    assert "--body-file" in argv and argv[argv.index("--body-file") + 1] == "-"
    assert options["input"] == "**[Nahida · PO]**\n\ntext"
    assert argv[:2] == ["gh", "pr"]


def test_should_read_the_open_pull_request_of_the_branch_when_the_lookup_finds_one():
    # Arrange
    answer = json.dumps([{"number": 42, "url": PR_URL}])
    target = _target(FakeRun((0, answer, "")))

    # Act
    found = target.find_pr("plan/epic-2")

    # Assert
    assert (found.number, found.url) == (42, PR_URL)


def test_should_answer_no_pull_request_when_the_branch_has_none_open():
    # Arrange
    target = _target(FakeRun((0, "[]", "")))

    # Act
    found = target.find_pr("plan/epic-2")

    # Assert
    assert found is None


def test_should_read_the_number_from_the_url_when_a_pull_request_is_created():
    # Arrange
    target = _target(FakeRun((0, f"{PR_URL}\n", "")))

    # Act
    opened = target.open_pr(NewPullRequest("plan/epic-2", "staging", "Plan", "body"))

    # Assert
    assert (opened.number, opened.url) == (42, PR_URL)


def test_should_open_a_draft_pr_for_the_user_when_the_request_asks_for_one():
    # Arrange
    mock_run = FakeRun((0, PR_URL, ""))
    target = _target(mock_run)

    # Act
    target.open_pr(
        NewPullRequest(
            "plan/epic-2",
            "staging",
            "Plan",
            "body",
            draft=True,
            assignee="octocat",
        )
    )

    # Assert
    [argv] = mock_run.argvs
    assert argv[argv.index("--draft")] == "--draft"
    assert argv[argv.index("--assignee") + 1] == "octocat"


def test_should_open_no_draft_and_name_no_assignee_when_the_request_sets_neither():
    # Arrange
    mock_run = FakeRun((0, PR_URL, ""))
    target = _target(mock_run)

    # Act
    target.open_pr(NewPullRequest("story/1-1", "staging", "Story", "body"))

    # Assert
    [argv] = mock_run.argvs
    assert "--draft" not in argv
    assert "--assignee" not in argv


def test_should_read_the_comment_id_from_the_url_when_an_issue_comment_is_posted():
    # Arrange
    mock_run = FakeRun((0, f"{COMMENT_URL}\n", ""))
    target = _target(mock_run)

    # Act
    comment = target.comment(60, "**[Nahida · PO]**\n\ntext")

    # Assert
    assert (comment.id, comment.url) == (1003, COMMENT_URL)
    assert mock_run.argvs[0][:4] == ["gh", "issue", "comment", "60"]


def test_should_post_a_json_body_when_a_review_thread_reply_runs():
    # Arrange
    answer = json.dumps({"id": 1009, "html_url": PR_URL})
    mock_run = FakeRun((0, answer, ""))
    target = _target(mock_run)

    # Act
    comment = target.comment(42, "a reply", in_reply_to=1001)

    # Assert
    assert (comment.id, comment.url) == (1009, PR_URL)
    [(argv, options)] = mock_run.calls
    assert argv[:2] == ["gh", "api"]
    assert argv[argv.index("--method") + 1] == "POST"
    assert argv[argv.index("--input") + 1] == "-"
    assert json.loads(options["input"]) == {"body": "a reply"}


def test_should_find_an_issue_comment_by_its_key_when_the_lookup_reads_the_comments():
    # Arrange
    answer = json.dumps(
        {
            "comments": [
                {"author": {"login": "x"}, "body": "other", "url": COMMENT_URL},
                {"body": "key=issue:po:abc", "url": COMMENT_URL},
            ]
        }
    )
    mock_run = FakeRun((0, answer, ""))
    target = _target(mock_run)

    # Act
    found = target.find_comment(60, "issue:po:abc", review_thread=False)

    # Assert
    assert (found.id, found.url) == (1003, COMMENT_URL)
    assert mock_run.argvs[0][:5] == ["gh", "issue", "view", "60", "--json"]


def test_should_read_every_page_when_the_review_comments_are_looked_up():
    # Arrange
    first = json.dumps([{"id": 1001, "body": "key=other", "html_url": PR_URL}])
    second = json.dumps([{"id": 1009, "body": "key=comment:pr-42:abc", "html_url": PR_URL}])
    mock_run = FakeRun((0, first + second, ""))
    target = _target(mock_run)

    # Act
    found = target.find_comment(42, "comment:pr-42:abc", review_thread=True)

    # Assert
    assert (found.id, found.url) == (1009, PR_URL)
    assert mock_run.argvs[0][-1] == "--paginate"


def test_should_find_the_issue_whose_body_carries_the_key_when_the_app_opened_it():
    # Arrange
    answer = json.dumps(
        [
            {"number": 59, "url": ISSUE_URL, "body": "no key"},
            {"number": 60, "url": ISSUE_URL, "body": "text\n\n<!-- key=issue:po:abc -->"},
        ]
    )
    mock_run = FakeRun((0, answer, ""))
    target = _target(mock_run)

    # Act
    found = target.find_issue("issue:po:abc")

    # Assert
    assert (found.number, found.url) == (60, ISSUE_URL)
    argv = mock_run.argvs[0]
    assert argv[:2] == ["gh", "issue"]
    assert argv[argv.index("--app") + 1] == "celestia-factory"
    assert argv[argv.index("--limit") + 1] == "50"


def test_should_pass_each_label_and_the_user_when_an_issue_is_created_with_both():
    # Arrange
    mock_run = FakeRun((0, f"{ISSUE_URL}\n", ""))
    target = _target(mock_run)

    # Act
    issue = target.open_issue(
        NewIssue("Ready to try", "body", labels=("factory:release", "factory:story"), assignee="octocat")
    )

    # Assert
    assert (issue.number, issue.url) == (60, ISSUE_URL)
    argv = mock_run.argvs[0]
    assert [argv[index + 1] for index, value in enumerate(argv) if value == "--label"] == [
        "factory:release",
        "factory:story",
    ]
    assert argv[argv.index("--assignee") + 1] == "octocat"


def test_should_close_the_issue_as_completed_when_the_opener_acted_on_the_answer():
    # Arrange
    mock_run = FakeRun((0, "", ""))
    target = _target(mock_run)

    # Act
    target.close_issue(57)

    # Assert
    assert mock_run.argvs[0] == [
        "gh",
        "issue",
        "close",
        "57",
        "--reason",
        "completed",
        "--repo",
        "acme/shop",
    ]


def test_should_read_each_comment_with_its_author_time_and_url_when_the_issue_is_watched():
    # Arrange
    answer = json.dumps(
        {
            "comments": [
                {
                    "author": {"login": "octocat"},
                    "body": "unlock after 15 min is fine",
                    "createdAt": "2026-11-02T08:30:00Z",
                    "url": COMMENT_URL,
                }
            ]
        }
    )
    mock_run = FakeRun((0, answer, ""))
    target = _target(mock_run)

    # Act
    comments = target.issue_comments(60)

    # Assert
    [comment] = comments
    assert (comment.id, comment.author, comment.url) == (1003, "octocat", COMMENT_URL)
    assert comment.body == "unlock after 15 min is fine"
    assert comment.created_at == datetime(2026, 11, 2, 8, 30, tzinfo=UTC)
    assert mock_run.argvs[0] == [
        "gh",
        "issue",
        "view",
        "60",
        "--json",
        "comments",
        "--repo",
        "acme/shop",
    ]


def test_should_read_the_issue_state_in_upper_case_when_the_watch_checks_it():
    # Arrange
    mock_run = FakeRun((0, json.dumps({"state": "closed"}), ""))
    target = _target(mock_run)

    # Act
    state = target.issue_state(60)

    # Assert
    assert state == "CLOSED"
    assert mock_run.argvs[0] == [
        "gh",
        "issue",
        "view",
        "60",
        "--json",
        "state",
        "--repo",
        "acme/shop",
    ]


def test_should_read_a_pull_request_with_its_branches_and_merge_time_when_the_merge_needs_them():
    # Arrange
    answer = json.dumps(
        {
            "number": 42,
            "url": PR_URL,
            "headRefOid": "abc123",
            "headRefName": "plan/epic-3",
            "baseRefName": "staging",
            "state": "MERGED",
            "mergedAt": "2026-11-02T08:00:00Z",
            "title": "3: the plan",
        }
    )
    mock_run = FakeRun((0, answer, ""))
    target = _target(mock_run)

    # Act
    pull = target.read_pr(42)

    # Assert
    assert (pull.number, pull.url, pull.head_sha, pull.state) == (42, PR_URL, "abc123", "MERGED")
    assert (pull.head_branch, pull.base_branch) == ("plan/epic-3", "staging")
    assert (pull.merged_at, pull.title) == ("2026-11-02T08:00:00Z", "3: the plan")
    assert mock_run.argvs[0] == [
        "gh",
        "pr",
        "view",
        "42",
        "--json",
        "number,url,headRefOid,headRefName,state,mergedAt,baseRefName,title,isDraft,labels,body,author",
        "--repo",
        "acme/shop",
    ]


def test_should_answer_no_merge_time_when_the_pull_request_is_still_open():
    # Arrange
    answer = json.dumps(
        {
            "number": 42,
            "url": PR_URL,
            "headRefOid": "abc123",
            "headRefName": "plan/epic-3",
            "baseRefName": "staging",
            "state": "OPEN",
            "mergedAt": "",
            "title": "3: the plan",
        }
    )
    target = _target(FakeRun((0, answer, "")))

    # Act
    pull = target.read_pr(42)

    # Assert
    assert pull.merged_at is None


def test_should_read_every_check_run_of_the_sha_when_the_evidence_needs_the_checks():
    # Arrange
    pages = json.dumps(
        {
            "total_count": 2,
            "check_runs": [
                {
                    "name": "factory-quality",
                    "status": "completed",
                    "conclusion": "success",
                    "app": {"slug": "celestia-factory"},
                },
                {
                    "name": "lint",
                    "status": "in_progress",
                    "conclusion": None,
                    "app": {"slug": "celestia-factory"},
                },
            ],
        }
    )
    mock_run = FakeRun((0, pages, ""))
    target = _target(mock_run)

    # Act
    runs = target.check_runs("abc123")

    # Assert
    assert [(run.name, run.status, run.conclusion) for run in runs] == [
        ("factory-quality", "completed", "success"),
        ("lint", "in_progress", None),
    ]
    assert mock_run.argvs[0] == [
        "gh",
        "api",
        "repos/acme/shop/commits/abc123/check-runs",
        "--paginate",
    ]


def test_should_count_a_factory_quality_run_from_another_app_when_github_attributes_it_there():
    # Arrange
    pages = json.dumps(
        {
            "total_count": 4,
            "check_runs": [
                {
                    "name": "factory-quality/tests",
                    "status": "completed",
                    "conclusion": "success",
                    "app": {"slug": "github-actions"},
                },
                {
                    "name": "security-scan",
                    "status": "completed",
                    "conclusion": "success",
                    "app": {"slug": "github-actions"},
                },
                {
                    "name": "factory-qualityx",
                    "status": "completed",
                    "conclusion": "success",
                    "app": {"slug": "github-actions"},
                },
                {
                    "name": "factory-quality-audit",
                    "status": "completed",
                    "conclusion": "success",
                    "app": {"slug": "github-actions"},
                },
            ],
        }
    )
    target = _target(FakeRun((0, pages, "")))

    # Act
    runs = target.check_runs("abc123")

    # Assert
    assert [(run.name, run.conclusion) for run in runs] == [("factory-quality/tests", "success")]


def test_should_ignore_a_foreign_app_that_posts_the_factory_quality_name():
    # Arrange
    pages = json.dumps(
        {
            "total_count": 2,
            "check_runs": [
                {
                    "name": "factory-quality",
                    "status": "completed",
                    "conclusion": "failure",
                    "app": {"slug": "celestia-factory"},
                },
                {
                    "name": "factory-quality",
                    "status": "completed",
                    "conclusion": "success",
                    "app": {"slug": "other-app"},
                },
            ],
        }
    )
    target = _target(FakeRun((0, pages, "")))

    # Act
    runs = target.check_runs("abc123")

    # Assert
    assert [(run.name, run.conclusion) for run in runs] == [("factory-quality", "failure")]


def test_should_drop_a_foreign_in_progress_run_when_the_factory_runs_settled():
    # Arrange
    pages = json.dumps(
        {
            "total_count": 2,
            "check_runs": [
                {
                    "name": "factory-quality",
                    "status": "completed",
                    "conclusion": "success",
                    "app": {"slug": "celestia-factory"},
                },
                {
                    "name": "lint",
                    "status": "in_progress",
                    "conclusion": None,
                    "app": {"slug": "other-app"},
                },
            ],
        }
    )
    target = _target(FakeRun((0, pages, "")))

    # Act
    runs = target.check_runs("abc123")

    # Assert
    assert [(run.name, run.status) for run in runs] == [("factory-quality", "completed")]


def test_should_read_the_pr_of_a_merged_commit_when_the_readiness_grade_needs_it():
    # Arrange
    answer = json.dumps(
        [
            {
                "number": 42,
                "state": "closed",
                "merged_at": "2026-11-02T08:55:00Z",
                "base": {"ref": "staging"},
            }
        ]
    )
    mock_run = FakeRun((0, answer, ""))
    target = _target(mock_run)

    # Act
    number = target.pull_for_commit("abc123")

    # Assert
    assert number == 42
    assert mock_run.argvs[0] == ["gh", "api", "repos/acme/shop/commits/abc123/pulls"]


def test_should_answer_no_pr_when_a_commit_lists_none():
    # Arrange
    mock_run = FakeRun((0, json.dumps([]), ""))
    target = _target(mock_run)

    # Act
    number = target.pull_for_commit("abc123")

    # Assert
    assert number is None


def test_should_choose_the_merged_staging_pr_when_an_open_pr_is_listed_first():
    # Arrange
    answer = json.dumps(
        [
            {"number": 50, "state": "open", "merged_at": None, "base": {"ref": "staging"}},
            {
                "number": 42,
                "state": "closed",
                "merged_at": "2026-11-02T08:55:00Z",
                "base": {"ref": "staging"},
            },
        ]
    )
    target = _target(FakeRun((0, answer, "")))

    # Act
    number = target.pull_for_commit("abc123")

    # Assert
    assert number == 42


def test_should_answer_no_pr_when_only_an_open_pr_is_listed():
    # Arrange
    answer = json.dumps([{"number": 50, "state": "open", "merged_at": None, "base": {"ref": "staging"}}])
    target = _target(FakeRun((0, answer, "")))

    # Act
    number = target.pull_for_commit("abc123")

    # Assert
    assert number is None


def test_should_answer_no_pr_when_the_merged_pr_targets_main():
    # Arrange
    answer = json.dumps(
        [
            {
                "number": 60,
                "state": "closed",
                "merged_at": "2026-11-02T08:55:00Z",
                "base": {"ref": "main"},
            }
        ]
    )
    target = _target(FakeRun((0, answer, "")))

    # Act
    number = target.pull_for_commit("abc123")

    # Assert
    assert number is None


def test_should_choose_the_newest_merge_when_two_prs_merged_into_staging():
    # Arrange
    answer = json.dumps(
        [
            {
                "number": 41,
                "state": "closed",
                "merged_at": "2026-11-02T08:50:00Z",
                "base": {"ref": "staging"},
            },
            {
                "number": 42,
                "state": "closed",
                "merged_at": "2026-11-02T08:55:00Z",
                "base": {"ref": "staging"},
            },
        ]
    )
    target = _target(FakeRun((0, answer, "")))

    # Act
    number = target.pull_for_commit("abc123")

    # Assert
    assert number == 42


def test_should_choose_the_setup_head_over_a_later_pr_when_both_name_the_commit():
    # Arrange
    answer = json.dumps(
        [
            {
                "number": 40,
                "state": "closed",
                "merged_at": "2026-11-02T08:50:00Z",
                "base": {"ref": "main"},
                "head": {"ref": "setup/stack"},
            },
            {
                "number": 41,
                "state": "closed",
                "merged_at": "2026-11-02T08:55:00Z",
                "base": {"ref": "main"},
                "head": {"ref": "story/4-2"},
            },
        ]
    )
    target = _target(FakeRun((0, answer, "")))

    # Act
    number = target.pull_for_commit("abc123", base="main")

    # Assert
    assert number == 40


def test_should_answer_every_merged_pull_into_the_base_when_a_commit_lists_two():
    # Arrange
    answer = json.dumps(
        [
            {
                "number": 40,
                "state": "closed",
                "merged_at": "2026-11-02T08:50:00Z",
                "base": {"ref": "main"},
                "head": {"ref": "setup/stack"},
            },
            {
                "number": 41,
                "state": "closed",
                "merged_at": "2026-11-02T08:55:00Z",
                "base": {"ref": "main"},
                "head": {"ref": "story/4-2"},
            },
            {
                "number": 42,
                "state": "closed",
                "merged_at": "2026-11-02T08:56:00Z",
                "base": {"ref": "staging"},
                "head": {"ref": "story/4-2"},
            },
        ]
    )
    target = _target(FakeRun((0, answer, "")))

    # Act
    numbers = target.merged_pulls_for_commit("abc123", base="main")

    # Assert
    assert numbers == (40, 41)


def test_should_answer_no_pr_when_github_answers_404_to_the_commit_read():
    # Arrange
    mock_run = FakeRun((1, "", "HTTP 404: Not Found"))
    target = _target(mock_run)

    # Act
    number = target.pull_for_commit("abc123")

    # Assert
    assert number is None
    assert mock_run.argvs[0] == ["gh", "api", "repos/acme/shop/commits/abc123/pulls"]


def test_should_read_the_author_login_when_an_issue_is_checked():
    # Arrange
    mock_run = FakeRun((0, json.dumps({"author": {"login": "octocat"}}), ""))
    target = _target(mock_run)

    # Act
    author = target.issue_author(57)

    # Assert
    assert author == "octocat"
    assert mock_run.argvs[0] == ["gh", "issue", "view", "57", "--json", "author", "--repo", "acme/shop"]


def test_should_force_the_label_and_name_the_repo_when_a_label_is_created():  # Arrange
    mock_run = FakeRun((0, "", ""))
    target = _target(mock_run)

    # Act
    target.create_label("factory:escalation")

    # Assert
    assert mock_run.argvs[0] == [
        "gh",
        "label",
        "create",
        "factory:escalation",
        "--force",
        "--repo",
        "acme/shop",
    ]


@pytest.mark.parametrize("answer", [(4, "", "gh: not logged in"), (1, "", "HTTP 401: Bad credentials")])
def test_should_renew_the_token_and_run_again_when_gh_refuses_it(answer):
    # Arrange
    mock_run = FakeRun(answer, (0, PR_URL, ""))
    token = FakeToken()
    target = _target(mock_run, token)

    # Act
    target.create_label("factory:story")

    # Assert
    assert token.renewals == 1
    assert [options["env"]["GH_TOKEN"] for _, options in mock_run.calls] == ["token1", "token2"]


def test_should_answer_cf502_when_the_renewed_token_is_refused_too():
    # Arrange
    mock_run = FakeRun((1, "", "HTTP 401: Bad credentials"), (1, "", "HTTP 401: Bad credentials"))
    token = FakeToken()
    target = _target(mock_run, token)

    # Act
    act = lambda: target.create_label("factory:story")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.GITHUB_REJECTED
    assert token.renewals == 1


def test_should_wait_the_retry_after_and_run_again_when_github_answers_a_rate_limit():
    # Arrange
    clock = FakeClock()
    mock_run = FakeRun((1, "", "HTTP 403: API rate limit exceeded retry-after: 3"), (0, PR_URL, ""))
    target = _target(mock_run, clock=clock)

    # Act
    target.create_label("factory:story")

    # Assert
    assert clock.slept == [3.0]
    assert len(mock_run.calls) == 2


def test_should_wait_at_most_sixty_seconds_when_the_rate_limit_names_more():
    # Arrange
    clock = FakeClock()
    mock_run = FakeRun((1, "", "HTTP 403: rate limit retry-after: 600"), (0, PR_URL, ""))
    target = _target(mock_run, clock=clock)

    # Act
    target.create_label("factory:story")

    # Assert
    assert clock.slept == [60.0]


def test_should_answer_cf501_when_github_answers_the_rate_limit_again():
    # Arrange
    clock = FakeClock()
    limit = (1, "", "HTTP 403: API rate limit exceeded")
    target = _target(FakeRun(limit, limit), clock=clock)

    # Act
    act = lambda: target.create_label("factory:story")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.GITHUB_UNAVAILABLE


@pytest.mark.parametrize(
    ("answer", "message"),
    [
        (
            (1, "", "HTTP 403: Resource not accessible by integration"),
            "Resource not accessible by integration",
        ),
        ((1, "", "HTTP 404: Not Found"), "Not Found"),
        ((1, "", "HTTP 422: Validation Failed"), "Validation Failed"),
    ],
)
def test_should_answer_cf502_with_the_github_message_when_github_refuses(answer, message):
    # Arrange
    target = _target(FakeRun(answer))

    # Act
    act = lambda: target.create_label("factory:story")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.GITHUB_REJECTED
    assert message in raised.value.message


def test_should_answer_cf501_when_github_reports_a_server_fault():
    # Arrange
    target = _target(FakeRun((1, "", "HTTP 502: Bad gateway")))

    # Act
    act = lambda: target.create_label("factory:story")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.GITHUB_UNAVAILABLE


def test_should_answer_cf501_when_the_call_times_out():
    # Arrange
    target = _target(FakeRun(subprocess.TimeoutExpired("gh", 30)))

    # Act
    act = lambda: target.create_label("factory:story")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.GITHUB_UNAVAILABLE


def test_should_answer_cf501_when_gh_is_not_installed():
    # Arrange
    target = _target(FakeRun(FileNotFoundError("gh")))

    # Act
    act = lambda: target.create_label("factory:story")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.GITHUB_UNAVAILABLE


def test_should_keep_writes_one_second_apart_and_never_pace_a_lookup():
    # Arrange
    clock = FakeClock()
    mock_run = FakeRun((0, "", ""), (0, "[]", ""), (0, "", ""))
    target = _target(mock_run, clock=clock)

    # Act
    target.create_label("factory:story")
    target.find_pr("plan/epic-2")
    target.create_label("factory:release")

    # Assert
    assert clock.slept == [1.0]
    assert len(mock_run.calls) == 3


def test_should_not_wait_when_a_second_passed_since_the_last_write():
    # Arrange
    clock = FakeClock()
    target = _target(FakeRun((0, "", ""), (0, "", "")), clock=clock)

    # Act
    target.create_label("factory:story")
    clock.now += 5.0
    target.create_label("factory:release")

    # Assert
    assert clock.slept == []


def test_should_read_who_opened_each_pull_and_its_labels_when_the_watch_lists_them():
    # Arrange
    factory = {"login": f"app/{FakeToken().identity().slug}", "is_bot": True}
    user = {"login": "octocat", "is_bot": False}
    waits = {"isDraft": True, "assignees": [user]}
    head = "a" * 40
    setup = {"headRefName": "setup/ci", "headRefOid": head, "baseRefName": "main"}
    setup["labels"] = [{"name": "silver"}]
    answer = [
        {"number": 51, **setup, "author": factory, "isCrossRepository": False},
        {"number": 52, **setup, "author": user, "isCrossRepository": False},
        {"number": 53, **setup, "author": factory, "isCrossRepository": True, **waits},
    ]
    mock_run = FakeRun((0, json.dumps(answer), ""))
    target = _target(mock_run)

    # Act
    pulls = target.open_pulls()

    # Assert
    assert pulls == (
        OpenPull(51, "setup/ci", "main", ("silver",), True, head_sha=head),
        OpenPull(52, "setup/ci", "main", ("silver",), False, head_sha=head),
        OpenPull(53, "setup/ci", "main", ("silver",), False, True, ("octocat",), head),
    )
    fields = "number,headRefName,headRefOid,baseRefName,labels,author,isCrossRepository,isDraft,assignees"
    argv = ["gh", "pr", "list", "--state", "open", "--limit", "100", "--json", fields]
    assert mock_run.argvs[0] == [*argv, "--repo", "acme/shop"]


def test_should_add_manual_and_remove_no_label_when_only_the_user_can_merge():
    # Arrange
    mock_run = FakeRun((0, "", ""), (0, "", ""))
    target = _target(mock_run)

    # Act
    target.add_manual_label(51)

    # Assert
    assert mock_run.argvs[0][:4] == ["gh", "label", "create", "Manual"]
    assert mock_run.argvs[1][:6] == ["gh", "pr", "edit", "51", "--add-label", "Manual"]
    assert "--remove-label" not in mock_run.argvs[1]


def test_should_read_the_comments_of_a_pull_request_when_the_watch_polls_it():
    # Arrange
    answer = json.dumps(
        {
            "comments": [
                {
                    "author": {"login": "octocat"},
                    "body": "Approve it, but not the lockfile bump.",
                    "createdAt": "2026-11-02T08:45:00Z",
                    "url": f"{PR_URL}#issuecomment-2002",
                }
            ]
        }
    )
    mock_run = FakeRun((0, answer, ""))
    target = _target(mock_run)

    # Act
    comments = target.pull_comments(51)

    # Assert
    assert [(comment.id, comment.author) for comment in comments] == [(2002, "octocat")]
    assert comments[0].body == "Approve it, but not the lockfile bump."
    assert comments[0].created_at == datetime(2026, 11, 2, 8, 45, tzinfo=UTC)
    assert mock_run.argvs[0] == [
        "gh",
        "pr",
        "view",
        "51",
        "--json",
        "comments",
        "--repo",
        "acme/shop",
    ]


def test_should_read_the_reviews_of_a_pull_request_when_the_watch_waits_for_the_user():
    # Arrange
    answer = json.dumps(
        [
            {
                "id": 1000,
                "node_id": "PRR_kwDOA",
                "user": {"login": "octocat"},
                "body": "Approved, but rename the flag first.",
                "state": "APPROVED",
                "submitted_at": "2026-11-02T08:45:00Z",
            },
            {"id": 1001, "user": {"login": "hubber"}, "state": "PENDING"},
        ]
    )
    mock_run = FakeRun((0, answer, ""))
    target = _target(mock_run)

    # Act
    reviews = target.pull_reviews(51)

    # Assert
    assert [(review.id, review.author, review.state) for review in reviews] == [
        ("PRR_kwDOA", "octocat", "APPROVED")
    ]
    assert reviews[0].numeric_id == 1000
    assert reviews[0].submitted_at == datetime(2026, 11, 2, 8, 45, tzinfo=UTC)
    assert reviews[0].pull_url == PR_URL.replace("42", "51")
    assert reviews[0].body == "Approved, but rename the flag first."
    assert mock_run.argvs[0] == [
        "gh",
        "api",
        "repos/acme/shop/pulls/51/reviews",
        "--paginate",
    ]


def test_should_read_whether_the_pull_request_is_a_draft_when_the_merge_needs_it():
    # Arrange
    answer = json.dumps(
        {
            "number": 42,
            "url": PR_URL,
            "headRefOid": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
            "headRefName": "plan/epic-2",
            "state": "OPEN",
            "mergedAt": None,
            "baseRefName": "staging",
            "title": "Epic 2 plan",
            "isDraft": True,
        }
    )
    target = _target(FakeRun((0, answer, "")))

    # Act
    state = target.read_pr(42)

    # Assert
    assert state.is_draft is True


def test_should_read_the_inline_comments_of_a_pull_request_when_the_watch_reads_them():
    # Arrange
    answer = json.dumps(
        [
            {
                "id": 9001,
                "user": {"login": "octocat"},
                "body": "Rename this flag.",
                "created_at": "2026-11-02T08:45:00Z",
                "html_url": f"{PR_URL}#discussion_r9001",
                "pull_request_review_id": 7001,
            },
            {"body": "No id at all."},
        ]
    )
    mock_run = FakeRun((0, answer, ""))
    target = _target(mock_run)

    # Act
    comments = target.pull_inline_comments(51)

    # Assert
    [comment] = comments
    assert (comment.id, comment.author, comment.body) == (9001, "octocat", "Rename this flag.")
    assert comment.review_id == 7001
    assert comment.url == f"{PR_URL}#discussion_r9001"
    assert comment.created_at == datetime(2026, 11, 2, 8, 45, tzinfo=UTC)
    assert mock_run.argvs[0] == [
        "gh",
        "api",
        "repos/acme/shop/pulls/51/comments",
        "--paginate",
    ]


def test_should_mark_a_draft_pull_request_ready_when_the_merge_asks():
    # Arrange
    mock_run = FakeRun((0, "", ""))
    target = _target(mock_run)

    # Act
    target.ready_pr(42)

    # Assert
    assert mock_run.argvs[0] == ["gh", "pr", "ready", "42", "--repo", "acme/shop"]


def test_should_undo_ready_when_a_pull_request_becomes_a_draft():
    # Arrange
    mock_run = FakeRun((0, "", ""))
    target = _target(mock_run)

    # Act
    target.draft_pr(42)

    # Assert
    assert mock_run.argvs[0] == ["gh", "pr", "ready", "42", "--undo", "--repo", "acme/shop"]


def test_should_call_gh_pr_edit_add_assignee_when_assign_is_called():
    # Arrange
    mock_run = FakeRun((0, "", ""))
    target = _target(mock_run)

    # Act
    target.assign(42, "tannt")

    # Assert
    assert mock_run.argvs[0] == ["gh", "pr", "edit", "42", "--add-assignee", "tannt", "--repo", "acme/shop"]
    assert mock_run.calls[0][1].get("env", {}).get("GH_PROMPT_DISABLED") == "1"


def test_should_post_the_graded_check_on_the_sha_when_the_merge_gate_marks_it():
    # Arrange
    mock_run = FakeRun((0, json.dumps({"id": 9001}), ""))
    target = _target(mock_run)

    # Act
    target.post_check_run("factory/graded", "abc123", "merge:51:abc123", "Plan approved", "1 record")

    # Assert
    argv, options = mock_run.calls[0]
    assert argv == [
        "gh",
        "api",
        "repos/acme/shop/check-runs",
        "--method",
        "POST",
        "--input",
        "-",
    ]
    assert json.loads(options["input"]) == {
        "name": "factory/graded",
        "head_sha": "abc123",
        "status": "completed",
        "conclusion": "success",
        "external_id": "merge:51:abc123",
        "output": {"title": "Plan approved", "summary": "1 record"},
    }


def test_should_squash_merge_and_pin_the_head_when_the_gate_merges():
    # Arrange
    mock_run = FakeRun((0, "", ""))
    target = _target(mock_run)

    # Act
    target.merge_pr(51, "abc123")

    # Assert
    assert mock_run.argvs[0] == [
        "gh",
        "pr",
        "merge",
        "51",
        "--squash",
        "--match-head-commit",
        "abc123",
        "--repo",
        "acme/shop",
    ]


def test_should_send_the_subject_when_the_merge_names_one():
    # Arrange
    mock_run = FakeRun((0, "", ""))
    target = _target(mock_run)

    # Act
    target.merge_pr(51, "abc123", "5-7: Gold PRs merge (#51)")

    # Assert
    assert mock_run.argvs[0] == [
        "gh",
        "pr",
        "merge",
        "51",
        "--squash",
        "--match-head-commit",
        "abc123",
        "--subject",
        "5-7: Gold PRs merge (#51)",
        "--repo",
        "acme/shop",
    ]


PROJECT_ANSWER = json.dumps({"id": "PVT_kwHOAB12cd", "number": 3, "title": "Progress Board"})
FIELDS_ANSWER = json.dumps(
    {
        "fields": [
            {
                "id": "PVTSSF_lAHOAB12",
                "name": "Status",
                "options": [{"id": "f75ad846", "name": "Planned"}, {"id": "47fc9ee4", "name": "Merged"}],
            },
            {"id": "PVTF_lAHOAB12ep", "name": "Epic"},
        ],
        "totalCount": 2,
    }
)
FORBIDDEN = (1, "", "HTTP 403: Resource not accessible by integration")


def test_should_read_the_project_and_every_field_when_the_board_is_read():
    # Arrange
    mock_run = FakeRun((0, PROJECT_ANSWER, ""), (0, FIELDS_ANSWER, ""))
    target = _target(mock_run)

    # Act
    project = target.board_read("tannt", 3)

    # Assert
    assert project.project_id == "PVT_kwHOAB12cd"
    assert [(field.name, field.id) for field in project.fields] == [
        ("Status", "PVTSSF_lAHOAB12"),
        ("Epic", "PVTF_lAHOAB12ep"),
    ]
    assert project.field("Status").options == {"Planned": "f75ad846", "Merged": "47fc9ee4"}
    assert project.field("Order") is None
    assert mock_run.argvs[0] == ["gh", "project", "view", "3", "--owner", "tannt", "--format", "json"]
    assert mock_run.argvs[1] == ["gh", "project", "field-list", "3", "--owner", "tannt", "--format", "json"]


def test_should_leave_the_repository_flag_off_a_project_command_when_the_board_is_read():
    # Arrange
    mock_run = FakeRun((0, PROJECT_ANSWER, ""), (0, FIELDS_ANSWER, ""))
    target = _target(mock_run)

    # Act
    target.board_read("tannt", 3)

    # Assert
    assert all("--repo" not in argv for argv in mock_run.argvs)


def test_should_create_a_field_and_read_its_id_when_the_board_has_none():
    # Arrange
    mock_run = FakeRun((0, json.dumps({"id": "PVTF_lAHOAB12or"}), ""))
    target = _target(mock_run)

    # Act
    field = target.board_create_field("tannt", 3, "Order", "NUMBER")

    # Assert
    assert (field.name, field.id, field.options) == ("Order", "PVTF_lAHOAB12or", {})
    assert mock_run.argvs[0] == [
        "gh",
        "project",
        "field-create",
        "3",
        "--owner",
        "tannt",
        "--name",
        "Order",
        "--data-type",
        "NUMBER",
        "--format",
        "json",
    ]


def test_should_add_the_issue_by_its_number_when_the_board_item_is_added():
    # Arrange
    mock_run = FakeRun((0, json.dumps({"id": "PVTI_lAHOAB12cd4F"}), ""))
    target = _target(mock_run)

    # Act
    item = target.board_add_item("tannt", 3, 60)

    # Assert
    assert item == "PVTI_lAHOAB12cd4F"
    assert mock_run.argvs[0] == [
        "gh",
        "project",
        "item-add",
        "3",
        "--owner",
        "tannt",
        "--url",
        "https://github.com/acme/shop/issues/60",
        "--format",
        "json",
    ]


def test_should_set_a_text_field_and_a_number_field_when_the_board_item_is_edited():
    # Arrange
    mock_run = FakeRun((0, "", ""), (0, "", ""))
    target = _target(mock_run)

    # Act
    target.board_set("PVTI_lAHOAB12cd4F", "PVT_kwHOAB12cd", "PVTF_lAHOAB12ep", "epic-3 · The plan")
    target.board_set("PVTI_lAHOAB12cd4F", "PVT_kwHOAB12cd", "PVTF_lAHOAB12or", 14)

    # Assert
    assert mock_run.argvs[0] == [
        "gh",
        "project",
        "item-edit",
        "--id",
        "PVTI_lAHOAB12cd4F",
        "--project-id",
        "PVT_kwHOAB12cd",
        "--field-id",
        "PVTF_lAHOAB12ep",
        "--text",
        "epic-3 · The plan",
    ]
    assert mock_run.argvs[1][-2:] == ["--number", "14"]


def test_should_set_a_single_select_field_when_the_status_option_is_chosen():
    # Arrange
    mock_run = FakeRun((0, "", ""))
    target = _target(mock_run)

    # Act
    target.board_set_single_select("PVTI_lAHOAB12cd4F", "PVT_kwHOAB12cd", "PVTSSF_lAHOAB12", "98236657")

    # Assert
    assert mock_run.argvs[0] == [
        "gh",
        "project",
        "item-edit",
        "--id",
        "PVTI_lAHOAB12cd4F",
        "--project-id",
        "PVT_kwHOAB12cd",
        "--field-id",
        "PVTSSF_lAHOAB12",
        "--single-select-option-id",
        "98236657",
    ]


def test_should_retry_a_board_call_with_the_board_pat_when_the_app_is_refused_with_403():
    # Arrange
    mock_run = FakeRun(FORBIDDEN, (0, "", ""))
    target = _target(mock_run, board_token=lambda: "github_pat_board")

    # Act
    target.board_set("PVTI_lAHOAB12cd4F", "PVT_kwHOAB12cd", "PVTF_lAHOAB12or", 14)

    # Assert
    assert [options["env"]["GH_TOKEN"] for _, options in mock_run.calls] == [
        "token1",
        "github_pat_board",
    ]


def test_should_keep_the_app_token_when_a_command_is_not_a_board_call():
    # Arrange
    mock_run = FakeRun(FORBIDDEN)
    target = _target(mock_run, board_token=lambda: "github_pat_board")

    # Act
    act = lambda: target.create_label("factory:story")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.GITHUB_REJECTED
    assert len(mock_run.calls) == 1


def test_should_not_retry_with_the_board_pat_when_the_board_call_is_a_rate_limit():
    # Arrange
    clock = FakeClock()
    limit = (1, "", "HTTP 403: API rate limit exceeded")
    mock_run = FakeRun(limit, (0, "", ""))
    target = _target(mock_run, clock=clock, board_token=lambda: "github_pat_board")

    # Act
    target.board_set("PVTI_lAHOAB12cd4F", "PVT_kwHOAB12cd", "PVTF_lAHOAB12or", 14)

    # Assert
    assert [options["env"]["GH_TOKEN"] for _, options in mock_run.calls] == ["token1", "token1"]
    assert clock.slept == [60.0]


def test_should_answer_cf502_when_the_board_pat_is_refused_too():
    # Arrange
    mock_run = FakeRun(FORBIDDEN, FORBIDDEN)
    target = _target(mock_run, board_token=lambda: "github_pat_board")

    # Act
    act = lambda: target.board_read("tannt", 3)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.GITHUB_REJECTED
    assert "Resource not accessible by integration" in raised.value.message


def test_should_answer_cf502_when_no_board_pat_is_configured_and_the_app_is_refused():
    # Arrange
    mock_run = FakeRun(FORBIDDEN)
    target = _target(mock_run)

    # Act
    act = lambda: target.board_read("tannt", 3)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.GITHUB_REJECTED
    assert len(mock_run.calls) == 1


def test_should_read_the_head_of_main_when_the_watch_stores_its_cursor():
    # Arrange
    mock_run = FakeRun((0, json.dumps({"sha": "9d4e0f1a2b3c4d5e6f708192a3b4c5d6e7f80912"}), ""))
    target = _target(mock_run)

    # Act
    head = target.main_sha(MainBranch())

    # Assert
    assert head == "9d4e0f1a2b3c4d5e6f708192a3b4c5d6e7f80912"
    assert mock_run.argvs[0] == ["gh", "api", "repos/acme/shop/commits/main"]


def test_should_read_the_head_of_the_configured_branch_with_its_slash_quoted_when_main_branch_is_set():
    # Arrange
    mock_run = FakeRun((0, json.dumps({"sha": "9d4e0f1a2b3c4d5e6f708192a3b4c5d6e7f80912"}), ""))
    target = _target(mock_run)

    # Act
    target.main_sha(MainBranch("idea/x"))

    # Assert
    assert mock_run.argvs[0] == ["gh", "api", "repos/acme/shop/commits/idea%2Fx"]


def test_should_find_the_review_by_its_commit_and_body_when_the_body_holds_no_key():
    # Arrange
    first = json.dumps(
        [
            {
                "id": 999,
                "commit_id": "1111111111111111111111111111111111111111",
                "body": "Send back: 2 findings.",
                "user": {"login": "celestia-factory[bot]"},
                "html_url": PR_URL,
            }
        ]
    )
    second = json.dumps(
        [
            {
                "id": 1000,
                "commit_id": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
                "body": "Approve.",
                "user": {"login": "celestia-factory[bot]"},
                "html_url": PR_URL,
            }
        ]
    )
    mock_run = FakeRun((0, first + second, ""))
    target = _target(mock_run)

    # Act
    found = target.find_review(42, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "Approve.")

    # Assert
    assert (found.id, found.url) == (1000, PR_URL)
    assert mock_run.argvs[0] == ["gh", "api", "repos/acme/shop/pulls/42/reviews", "--paginate"]


def test_should_compare_the_bodies_with_their_surrounding_whitespace_stripped():
    # Arrange
    answer = json.dumps(
        [
            {
                "id": 1000,
                "commit_id": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
                "body": "\n Approve. \n",
                "user": {"login": "celestia-factory[bot]"},
                "html_url": PR_URL,
            }
        ]
    )
    target = _target(FakeRun((0, answer, "")))

    # Act
    found = target.find_review(42, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "Approve.")

    # Assert
    assert (found.id, found.url) == (1000, PR_URL)


def test_should_answer_cf104_when_the_sha_holds_a_factory_review_with_another_body():
    # Arrange
    answer = json.dumps(
        [
            {
                "id": 1000,
                "commit_id": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
                "body": "Send back: 2 findings.",
                "user": {"login": "celestia-factory[bot]"},
                "html_url": PR_URL,
            }
        ]
    )
    target = _target(FakeRun((0, answer, "")))

    # Act
    act = lambda: target.find_review(42, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "Approve.")

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.REQUEST_ID_REUSED
    assert "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345" in raised.value.message


@pytest.mark.parametrize("empty", ["", None])
@pytest.mark.parametrize(("verdict", "found_id"), [(None, None), ("Approve.", 1002)])
def test_should_skip_the_empty_review_of_a_thread_reply_when_the_lookup_runs(empty, verdict, found_id):
    # Arrange
    sha = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
    review = {"commit_id": sha, "user": {"login": "celestia-factory[bot]"}, "html_url": PR_URL}
    reviews = [review | {"id": 1001, "body": empty}]
    if verdict is not None:
        reviews.append(review | {"id": 1002, "body": verdict})
    target = _target(FakeRun((0, json.dumps(reviews), "")))

    # Act
    found = target.find_review(42, sha, "Approve.")

    # Assert
    assert (found and found.id) == found_id


def test_should_ignore_a_review_on_another_sha_when_the_lookup_runs():
    # Arrange
    answer = json.dumps(
        [
            {
                "id": 999,
                "commit_id": "1111111111111111111111111111111111111111",
                "body": "Approve.",
                "user": {"login": "celestia-factory[bot]"},
                "html_url": PR_URL,
            }
        ]
    )
    target = _target(FakeRun((0, answer, "")))

    # Act
    found = target.find_review(42, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "Approve.")

    # Assert
    assert found is None


def test_should_ignore_a_human_review_at_the_sha_with_the_same_body():
    # Arrange
    answer = json.dumps(
        [
            {
                "id": 999,
                "commit_id": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
                "body": "Approve.",
                "user": {"login": "octocat"},
                "html_url": PR_URL,
            }
        ]
    )
    target = _target(FakeRun((0, answer, "")))

    # Act
    found = target.find_review(42, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "Approve.")

    # Assert
    assert found is None


def test_should_ignore_a_human_review_at_the_sha_with_another_body():
    # Arrange
    answer = json.dumps(
        [
            {
                "id": 999,
                "commit_id": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
                "body": "Copilot reviewed this and found nothing.",
                "user": {"login": "Copilot"},
                "html_url": PR_URL,
            }
        ]
    )
    target = _target(FakeRun((0, answer, "")))

    # Act
    found = target.find_review(42, "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "Approve.")

    # Assert
    assert found is None


def test_should_raise_the_line_refusal_when_422_is_a_validation_failure():
    # Arrange
    answer = (1, "", "HTTP 422: Validation Failed (pull_request_review_thread.line: invalid)")
    target = _target(FakeRun(answer))
    review = NewReview(
        "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
        "Send back: 1 finding.",
        (ReviewComment("src/auth/lock.py", 18, "1. [blocking] PRD FR-12 AC2: The lock never ends."),),
    )

    # Act
    act = lambda: target.create_review(42, review)

    # Assert
    with pytest.raises(ReviewLineRefused) as raised:
        act()
    assert "Validation Failed" in str(raised.value)


def test_should_raise_the_line_refusal_when_422_does_not_name_the_thread_field():
    # Arrange
    target = _target(FakeRun((1, "", "HTTP 422: Validation Failed")))
    review = NewReview(
        "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
        "Send back: 1 finding.",
        (ReviewComment("src/auth/lock.py", 18, "1. [blocking] PRD FR-12 AC2: The lock never ends."),),
    )

    # Act
    act = lambda: target.create_review(42, review)

    # Assert
    with pytest.raises(ReviewLineRefused):
        act()


def test_should_answer_cf502_when_422_answers_a_review_with_no_inline_comment():
    # Arrange
    target = _target(FakeRun((1, "", "HTTP 422: Validation Failed (pull_request_review_thread.line)")))
    review = NewReview("3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "Approve.")

    # Act
    act = lambda: target.create_review(42, review)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.GITHUB_REJECTED


def test_should_send_one_comment_review_with_a_right_side_comment_when_a_verdict_is_posted():
    # Arrange
    answer = json.dumps({"id": 1000, "html_url": PR_URL})
    mock_run = FakeRun((0, answer, ""))
    target = _target(mock_run)
    review = NewReview(
        "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
        "Send back: 1 finding.\n\n<!-- key=review:42-abc:1 -->",
        (ReviewComment("src/auth/lock.py", 18, "1. [blocking] PRD FR-12 AC2: The lock never ends."),),
    )

    # Act
    posted = target.create_review(42, review)

    # Assert
    assert (posted.id, posted.url) == (1000, PR_URL)
    argv, options = mock_run.calls[0]
    assert argv == [
        "gh",
        "api",
        "repos/acme/shop/pulls/42/reviews",
        "--method",
        "POST",
        "--input",
        "-",
    ]
    assert json.loads(options["input"]) == {
        "commit_id": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
        "body": "Send back: 1 finding.\n\n<!-- key=review:42-abc:1 -->",
        "event": "COMMENT",
        "comments": [
            {
                "path": "src/auth/lock.py",
                "line": 18,
                "side": "RIGHT",
                "body": "1. [blocking] PRD FR-12 AC2: The lock never ends.",
            }
        ],
    }


def test_should_read_the_id_path_line_and_body_when_the_named_review_s_comments_are_read():
    # Arrange
    answer = json.dumps(
        [
            {
                "id": 1001,
                "path": "src/auth/lock.py",
                "line": 18,
                "body": "1. [blocking] PRD FR-12 AC2: The lock never ends.",
            }
        ]
    )
    mock_run = FakeRun((0, answer, ""))
    target = _target(mock_run)

    # Act
    comments = target.review_comments(42, 1000)

    # Assert
    assert comments == ((1001, "src/auth/lock.py", 18, "1. [blocking] PRD FR-12 AC2: The lock never ends."),)
    assert mock_run.argvs[0] == [
        "gh",
        "api",
        "repos/acme/shop/pulls/42/reviews/1000/comments",
        "--paginate",
    ]


def test_should_keep_the_original_line_when_an_outdated_comment_reports_a_null_line():
    # Arrange
    answer = json.dumps(
        [
            {
                "id": 1002,
                "path": "src/auth/lock.py",
                "line": None,
                "original_line": 18,
                "body": "Outdated finding.",
            }
        ]
    )
    target = _target(FakeRun((0, answer, "")))

    # Act
    comments = target.review_comments(42, 1000)

    # Assert
    assert comments == ((1002, "src/auth/lock.py", 18, "Outdated finding."),)


def test_should_keep_an_anchorless_comment_when_github_names_no_line():
    # Arrange
    answer = json.dumps([{"id": 1003, "path": "src/auth/lock.py", "line": None, "body": "No line at all."}])
    target = _target(FakeRun((0, answer, "")))

    # Act
    comments = target.review_comments(42, 1000)

    # Assert
    assert comments == ((1003, "src/auth/lock.py", None, "No line at all."),)


def test_should_keep_the_anchor_when_github_names_no_readable_comment_id():
    # Arrange
    answer = json.dumps([{"path": "src/auth/lock.py", "line": 18, "body": "No id at all."}])
    target = _target(FakeRun((0, answer, "")))

    # Act
    comments = target.review_comments(42, 1000)

    # Assert
    assert comments == ((None, "src/auth/lock.py", 18, "No id at all."),)


def test_should_read_every_pr_comment_body_with_its_author_when_a_repair_needs_them():
    # Arrange
    answer = json.dumps(
        [
            {"user": {"login": "celestia-factory[bot]"}, "body": "one"},
            {"user": {"login": "octocat"}, "body": "two"},
        ]
    )
    mock_run = FakeRun((0, answer, ""))
    target = _target(mock_run)

    # Act
    bodies = target.pull_comment_bodies(42)

    # Assert
    assert bodies == (("celestia-factory[bot]", "one"), ("octocat", "two"))
    assert mock_run.argvs[0] == ["gh", "api", "repos/acme/shop/issues/42/comments", "--paginate"]


def test_should_read_a_pr_comment_with_no_user_as_not_the_factory_s():
    # Arrange
    answer = json.dumps([{"body": "one"}])
    target = _target(FakeRun((0, answer, "")))

    # Act
    bodies = target.pull_comment_bodies(42)

    # Assert
    assert bodies == (("", "one"),)


def test_should_name_the_factory_bot_login_when_the_repair_checks_authorship():
    # Arrange
    target = _target(FakeRun())

    # Act
    login = target.bot_login()

    # Assert
    assert login == "celestia-factory[bot]"


def test_should_answer_cf502_when_github_answers_404_to_a_review():
    # Arrange
    target = _target(FakeRun((1, "", "HTTP 404: Not Found")))

    # Act
    act = lambda: target.create_review(42, NewReview("3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345", "Approve."))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.GITHUB_REJECTED
    assert "Not Found" in raised.value.message


def test_should_use_the_staging_branch_constant_when_the_commit_pr_is_filtered():
    # Arrange
    target = STAGING_BRANCH

    # Act
    name = target

    # Assert
    assert name == "staging"


def test_should_compare_a_naive_and_an_aware_merge_time_without_raising():
    # Arrange
    answer = json.dumps(
        [
            {
                "number": 41,
                "state": "closed",
                "merged_at": "2026-11-02T08:00:00",
                "base": {"ref": "staging"},
            },
            {
                "number": 42,
                "state": "closed",
                "merged_at": "2026-11-02T09:00:00Z",
                "base": {"ref": "staging"},
            },
        ]
    )
    target = _target(FakeRun((0, answer, "")))

    # Act
    number = target.pull_for_commit("abc123")

    # Assert
    assert number == 42


def test_should_ignore_a_pr_whose_merge_time_does_not_parse():
    # Arrange
    answer = json.dumps(
        [
            {
                "number": 41,
                "state": "closed",
                "merged_at": "yesterday",
                "base": {"ref": "staging"},
            },
            {
                "number": 42,
                "state": "closed",
                "merged_at": "2026-11-02T09:00:00Z",
                "base": {"ref": "staging"},
            },
        ]
    )
    target = _target(FakeRun((0, answer, "")))

    # Act
    number = target.pull_for_commit("abc123")

    # Assert
    assert number == 42


def test_should_read_each_user_issue_with_its_title_time_and_excerpt_when_the_watch_polls():
    # Arrange
    answer = json.dumps(
        [
            {
                "number": 63,
                "url": "https://github.com/acme/shop/issues/63",
                "title": "Login is blank",
                "createdAt": "2026-11-02T08:30:00Z",
                "body": "The login page is blank.\n\nSteps: open /login.",
            }
        ]
    )
    mock_run = FakeRun((0, answer, ""))
    target = _target(mock_run)

    # Act
    issues = target.user_issues("octocat")

    # Assert
    [issue] = issues
    assert (issue.number, issue.title, issue.url) == (
        63,
        "Login is blank",
        "https://github.com/acme/shop/issues/63",
    )
    assert issue.created_at == datetime(2026, 11, 2, 8, 30, tzinfo=UTC)
    assert issue.excerpt == "The login page is blank. Steps: open /login."
    assert issue.body == "The login page is blank.\n\nSteps: open /login."
    assert issue.factory is False
    assert mock_run.argvs[0] == [
        "gh",
        "issue",
        "list",
        "--author",
        "octocat",
        "--state",
        "open",
        "--limit",
        "50",
        "--json",
        "number,url,title,createdAt,body",
        "--repo",
        "acme/shop",
    ]


def test_should_skip_a_broken_entry_when_the_issue_list_reads():
    # Arrange
    answer = json.dumps(
        [
            {"number": 64, "title": "No URL"},
            {
                "number": 63,
                "url": "https://github.com/acme/shop/issues/63",
                "title": "Login is blank",
                "createdAt": "2026-11-02T08:30:00Z",
                "body": "The login page is blank.",
            },
        ]
    )
    mock_run = FakeRun((0, answer, ""))
    target = _target(mock_run)

    # Act
    issues = target.user_issues("octocat")

    # Assert
    assert [issue.number for issue in issues] == [63]


def test_should_mark_an_issue_that_carries_the_factory_marker_when_the_watch_lists_the_users_issues():
    # Arrange
    answer = json.dumps(
        [
            {
                "number": 64,
                "url": "https://github.com/acme/shop/issues/64",
                "title": "The login flow is ready to try",
                "createdAt": "2026-11-02T08:30:00Z",
                "body": "Ready to try.\n\n<!-- factory-agent=delivery-manager; key=release:6.1 -->",
            },
            {
                "number": 63,
                "url": "https://github.com/acme/shop/issues/63",
                "title": "Login is blank",
                "createdAt": "2026-11-02T08:30:00Z",
                "body": "The login page is blank.",
            },
        ]
    )
    mock_run = FakeRun((0, answer, ""))
    target = _target(mock_run)

    # Act
    issues = target.user_issues("octocat")

    # Assert
    assert [(issue.number, issue.factory) for issue in issues] == [(64, True), (63, False)]


def test_should_mark_an_issue_when_its_factory_marker_lies_past_the_excerpt():
    # Arrange
    body = f"{'x' * 150}\n\n<!-- factory-agent=delivery-manager; key=release:6.1 -->"
    answer = json.dumps(
        [
            {
                "number": 64,
                "url": "https://github.com/acme/shop/issues/64",
                "title": "The login flow is ready to try",
                "createdAt": "2026-11-02T08:30:00Z",
                "body": body,
            }
        ]
    )
    mock_run = FakeRun((0, answer, ""))
    target = _target(mock_run)

    # Act
    issues = target.user_issues("octocat")

    # Assert
    [issue] = issues
    assert issue.factory is True
    assert FACTORY_MARKER not in issue.excerpt


def test_should_read_the_check_summary_when_the_run_reported_one():
    # Arrange
    pages = json.dumps(
        {
            "total_count": 1,
            "check_runs": [
                {
                    "name": "factory-quality/tests",
                    "status": "completed",
                    "conclusion": "failure",
                    "app": {"slug": "celestia-factory"},
                    "output": {"title": "failed: tests", "summary": "3 tests failed\nE   assert 1 == 2"},
                }
            ],
        }
    )
    target = _target(FakeRun((0, pages, "")))

    # Act
    [run] = target.check_runs("abc123")

    # Assert
    assert run.summary == "3 tests failed\nE   assert 1 == 2"


def test_should_read_the_title_when_the_check_summary_is_empty():
    # Arrange
    pages = json.dumps(
        {
            "total_count": 1,
            "check_runs": [
                {
                    "name": "factory-quality/tests",
                    "status": "completed",
                    "conclusion": "failure",
                    "app": {"slug": "celestia-factory"},
                    "output": {"title": "failed: tests", "summary": ""},
                }
            ],
        }
    )
    target = _target(FakeRun((0, pages, "")))

    # Act
    [run] = target.check_runs("abc123")

    # Assert
    assert run.summary == "failed: tests"


def test_should_strip_the_html_when_the_check_summary_holds_tags():
    # Arrange
    pages = json.dumps(
        {
            "total_count": 1,
            "check_runs": [
                {
                    "name": "factory-quality/tests",
                    "status": "completed",
                    "conclusion": "failure",
                    "app": {"slug": "celestia-factory"},
                    "output": {
                        "title": "failed: tests",
                        "summary": "<b>3 tests failed</b> &amp; more<br>E   assert 1 == 2",
                    },
                }
            ],
        }
    )
    target = _target(FakeRun((0, pages, "")))

    # Act
    [run] = target.check_runs("abc123")

    # Assert
    assert run.summary == "3 tests failed & moreE   assert 1 == 2"


def _check_summary_run(summary: str):
    """One Factory check run whose summary is `summary`, read back through the real adapter."""
    pages = json.dumps(
        {
            "total_count": 1,
            "check_runs": [
                {
                    "name": "factory-quality/tests",
                    "status": "completed",
                    "conclusion": "failure",
                    "app": {"slug": "celestia-factory"},
                    "output": {"title": "failed: tests", "summary": summary},
                }
            ],
        }
    )
    [run] = _target(FakeRun((0, pages, ""))).check_runs("abc123")
    return run


def test_should_strip_an_escaped_tag_when_the_check_summary_holds_one():
    # Arrange
    summary = "&lt;script&gt;alert(1)&lt;/script&gt;"

    # Act
    run = _check_summary_run(summary)

    # Assert
    assert run.summary == "alert(1)"


def test_should_keep_angle_bracket_output_when_it_is_not_a_tag():
    # Arrange
    summary = "value <nil> and Vec<String>"

    # Act
    run = _check_summary_run(summary)

    # Assert
    assert run.summary == "value <nil> and Vec<String>"


@pytest.mark.parametrize("tag", ["iframe", "svg", "object"])
def test_should_strip_each_embedded_tag_when_the_check_summary_holds_one(tag):
    # Arrange
    summary = f"before <{tag}>inside</{tag}> after"

    # Act
    run = _check_summary_run(summary)

    # Assert
    assert run.summary == "before inside after"


def test_should_patch_the_comment_with_a_json_body_when_a_question_is_edited():
    # Arrange
    mock_run = FakeRun((0, json.dumps({"id": 1003, "html_url": COMMENT_URL}), ""))
    target = _target(mock_run)

    # Act
    comment = target.edit_comment(1003, "new words")

    # Assert
    assert (comment.id, comment.url) == (1003, COMMENT_URL)
    assert mock_run.argvs[0] == [
        "gh",
        "api",
        "repos/acme/shop/issues/comments/1003",
        "--method",
        "PATCH",
        "--input",
        "-",
    ]
    [(_, options)] = mock_run.calls
    assert json.loads(options["input"]) == {"body": "new words"}


def test_should_create_the_labels_then_keep_only_the_new_one_when_a_pr_is_graded():
    # Arrange
    mock_run = FakeRun(*[(0, "", "")] * 4)
    target = _target(mock_run)

    # Act
    target.set_grade_label(42, "gold")

    # Assert
    created = [argv[3] for argv in mock_run.argvs if argv[1:3] == ["label", "create"]]
    assert created == ["gold", "silver", "bronze"]
    assert all("--force" in argv and "--color" in argv for argv in mock_run.argvs[:3])
    assert mock_run.argvs[3][:10] == [
        "gh",
        "pr",
        "edit",
        "42",
        "--add-label",
        "gold",
        "--remove-label",
        "silver",
        "--remove-label",
        "bronze",
    ]
    assert "Manual" not in mock_run.argvs[3]


def test_should_list_only_the_repos_own_workflow_jobs_when_the_packet_asks_for_them():
    # Arrange
    pages = json.dumps(
        {
            "total_count": 4,
            "check_runs": [
                {"name": name, "status": "completed", "conclusion": "success", "app": {"slug": slug}}
                for name, slug in (
                    ("unit", "github-actions"),
                    ("factory-quality/tests", "github-actions"),
                    ("factory-quality", "celestia-factory"),
                    ("scan", "other-app"),
                )
            ],
        }
    )
    target = _target(FakeRun((0, pages, "")))

    # Act
    runs = target.repo_check_runs("abc123")

    # Assert
    assert [run.name for run in runs] == ["unit"]


def test_should_list_the_runs_of_any_other_app_when_the_merge_reads_them():
    # Arrange
    runs = [
        {"name": slug, "status": "completed", "conclusion": "failure", "app": {"slug": slug}}
        for slug in ("github-actions", "celestia-factory", "outside-ci")
    ]
    target = _target(FakeRun((0, json.dumps({"total_count": 3, "check_runs": runs}), "")))

    # Act
    found = target.other_check_runs("abc123")

    # Assert
    assert [(run.name, run.conclusion) for run in found] == [("outside-ci", "failure")]


def test_should_read_the_labels_and_the_text_of_a_pull_request_when_the_merge_reads_it():
    # Arrange
    answer = {
        "number": 42,
        "url": PR_URL,
        "headRefOid": "abc123",
        "headRefName": "proposal/x",
        "baseRefName": "main",
        "state": "OPEN",
        "title": "x",
        "labels": [{"name": "Manual"}, {"name": "silver"}],
        "body": "What was built",
    }
    target = _target(FakeRun((0, json.dumps(answer), "")))

    # Act
    pull = target.read_pr(42)

    # Assert
    assert pull.labels == ("Manual", "silver")
    assert pull.body == "What was built"


def test_should_name_a_deleted_file_and_both_paths_of_a_moved_file_when_the_changed_paths_are_read():
    # Arrange
    pages = json.dumps([{"filename": "new.py", "previous_filename": "old.py"}]) + json.dumps(
        [{"filename": "second-page.py", "status": "modified"}, {"filename": "gone.md", "status": "removed"}]
    )
    mock_run = FakeRun((0, pages, ""))
    target = _target(mock_run)

    # Act
    paths = target.pull_paths(42)

    # Assert
    assert paths == ("new.py", "old.py", "second-page.py", "gone.md")
    assert mock_run.argvs[0] == ["gh", "api", "repos/acme/shop/pulls/42/files", "--paginate"]


def test_should_send_the_whole_body_on_stdin_when_an_issue_is_edited():
    # Arrange
    mock_run = FakeRun((0, "", ""))
    target = _target(mock_run)

    # Act
    target.edit_issue(143, "the new body")

    # Assert
    assert mock_run.argvs[0] == [
        "gh",
        "issue",
        "edit",
        "143",
        "--body-file",
        "-",
        "--repo",
        "acme/shop",
    ]


def test_should_remove_the_assignee_when_unassign_is_called():
    # Arrange
    mock_run = FakeRun((0, "", ""))
    target = _target(mock_run)

    # Act
    target.unassign(42, "octocat")

    # Assert
    assert mock_run.argvs[0] == [
        "gh", "pr", "edit", "42", "--remove-assignee", "octocat", "--repo", "acme/shop",
    ]  # fmt: skip


def test_should_close_the_pr_and_keep_its_branch_when_close_pr_is_called():
    # Arrange
    mock_run = FakeRun((0, "", ""))
    target = _target(mock_run)

    # Act
    target.close_pr(42)

    # Assert
    assert mock_run.argvs[0] == ["gh", "pr", "close", "42", "--repo", "acme/shop"]


@pytest.mark.parametrize(
    ("author", "expected"),
    [({"login": f"app/{FakeToken().identity().slug}"}, True), ({"login": "octocat"}, False), (None, False)],
)
def test_should_say_whether_the_factory_opened_the_pr_when_it_reads_one(author, expected):
    # Arrange
    answer = {
        "number": 42,
        "url": PR_URL,
        "headRefOid": "abc123",
        "headRefName": "plan/epic-3",
        "baseRefName": "staging",
        "state": "OPEN",
        "title": "3: the plan",
        "author": author,
    }
    target = _target(FakeRun((0, json.dumps(answer), "")))

    # Act
    pull = target.read_pr(42)

    # Assert
    assert pull.by_factory is expected


def _graphql_page(connection, *nodes):
    page = {"pageInfo": {"hasNextPage": False, "endCursor": None}, "nodes": list(nodes)}
    return json.dumps({"data": {"repository": {"pullRequest": {connection: page}}}})


def _graphql_node(comment_id, **changes):
    return {
        "fullDatabaseId": str(comment_id),
        "url": f"https://github.com/acme/shop/pull/42#discussion_r{comment_id}",
        "createdAt": "2026-11-02T09:00:00Z",
        "body": f"finding {comment_id}",
        "author": {"login": "celestia-factory", "__typename": "Bot"},
        **changes,
    }


def test_should_read_every_page_of_threads_and_comments_when_review_threads_runs():
    # Arrange
    def thread(comment_id, resolved):
        first = {"nodes": [_graphql_node(comment_id)]}
        last = {"nodes": [_graphql_node(comment_id + 1, author={"login": "octocat", "__typename": "User"})]}
        return {"id": f"T{comment_id}", "isResolved": resolved, "first": first, "last": last}

    empty = {"id": "T0", "isResolved": False, "first": {"nodes": []}, "last": {"nodes": []}}
    pages = _graphql_page("reviewThreads", thread(10, True), empty)
    pages += _graphql_page("reviewThreads", thread(20, False))
    comments = _graphql_page("comments", {"id": "C30", "isMinimized": True, **_graphql_node(30, author=None)})
    mock_run = FakeRun((0, pages, ""), (0, comments, ""))
    target = _target(mock_run)

    # Act
    threads = target.review_threads(42)

    # Assert
    assert [(t.node_id, t.inline, t.settled, t.first.id, t.last.id) for t in threads] == [
        ("T10", True, True, 10, 11),
        ("T20", True, False, 20, 21),
        ("C30", False, True, 30, 30),
    ]
    assert (threads[0].first.author, threads[0].last.author) == ("celestia-factory[bot]", "octocat")
    assert threads[2].first.author == "ghost"
    for argv in mock_run.argvs:
        assert argv[:4] == ["gh", "api", "graphql", "--paginate"]
        assert argv[-1] == "number=42"
    threads_query, comments_query = (argv[5] for argv in mock_run.argvs)
    for query in (threads_query, comments_query):
        for name in ("fullDatabaseId", "url", "createdAt", "body", "author{login __typename}", "$endCursor"):
            assert name in query
    for name in ("isResolved", "first:comments(first:1)", "last:comments(last:1)"):
        assert name in threads_query
    assert "isMinimized" in comments_query


@pytest.mark.parametrize(
    "answer",
    [
        '{"data": {"repository": null}}',
        "{}",
        "not json",
        _graphql_page("reviewThreads", None),
        _graphql_page("reviewThreads", {"id": "T1", "first": {"nodes": [{}]}, "last": {"nodes": [{}]}}),
    ],
)
def test_should_refuse_cf502_when_the_thread_read_answers_no_pr(answer):
    # Arrange
    target = _target(FakeRun((0, answer, "")))

    # Act
    act = lambda: target.review_threads(42)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.GITHUB_REJECTED


@pytest.mark.parametrize(
    ("method", "mutation"),
    [
        ("resolve_thread", "resolveReviewThread(input:{threadId:$id})"),
        ("hide_comment", "classifier:RESOLVED"),
    ],
)
def test_should_name_the_node_in_the_mutation_when_a_finding_is_settled(method, mutation):
    # Arrange
    mock_run = FakeRun((0, "{}", ""))
    target = _target(mock_run)

    # Act
    getattr(target, method)("NODE_1")

    # Assert
    [argv] = mock_run.argvs
    assert argv[:3] == ["gh", "api", "graphql"]
    assert mutation in argv[4]
    assert argv[-1] == "id=NODE_1"


@pytest.mark.parametrize("category", sorted(set(CATEGORY_LABELS.values())))
def test_should_add_the_category_and_remove_no_label_when_a_pr_opens(category):
    # Arrange
    mock_run = FakeRun((0, "", ""), (0, "", ""))
    target = _target(mock_run)

    # Act
    target.add_category_label(51, category)

    # Assert
    created, edited = mock_run.argvs
    assert created[:4] == ["gh", "label", "create", category]
    assert "--force" in created
    assert "--color" in created
    assert edited[:6] == ["gh", "pr", "edit", "51", "--add-label", category]
    assert "--remove-label" not in edited


def test_should_list_the_merged_prs_of_a_branch_with_their_body_when_the_branch_merged():
    # Arrange
    own = {"number": 42, "url": PR_URL, "body": "key=pr:plan/epic-2:0a", "isCrossRepository": False}
    fork = {"number": 43, "url": PR_URL, "body": "from a fork", "isCrossRepository": True}
    mock_run = FakeRun((0, json.dumps([fork, own]), ""))
    target = _target(mock_run)

    # Act
    result = target.merged_pulls("plan/epic-2")

    # Assert
    assert result == (MergedPull(42, PR_URL, "key=pr:plan/epic-2:0a"),)
    fields = "number,url,body,isCrossRepository"
    argv = ["gh", "pr", "list", "--head", "plan/epic-2", "--state", "merged", "--json", fields]
    assert mock_run.argvs[0] == [*argv, "--repo", "acme/shop"]
