from pathlib import Path

from celestia.modules.control.usecases.fakes import FakeSnapshots
from celestia.modules.delivery.usecases.fakes import FakeRecords
from celestia.modules.github_writes.github_writes_controller import GithubWritesController
from celestia.modules.github_writes.usecases.close_pr_usecase import ClosePrUseCase
from celestia.modules.github_writes.usecases.fakes import FakeConfig, FakeGitHub, FakeSessions
from celestia.modules.github_writes.usecases.open_issue_usecase import OpenIssueUseCase
from celestia.modules.github_writes.usecases.open_pr_usecase import OpenPrUseCase
from celestia.modules.github_writes.usecases.post_comment_usecase import PostCommentUseCase
from celestia.modules.github_writes.usecases.push_own_branch_usecase import PushOwnBranchUseCase
from celestia.modules.github_writes.usecases.show_pr_usecase import ShowPrUseCase
from celestia.modules.publishing.usecases.fakes import FakeAppToken, FakeGit
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.pyyaml_parser import PyYamlParser
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT
from celestia.shared.files.repositories.yaml_plan_repository import YamlPlanRepository

PLAN_INDEX = DEFAULT_LAYOUT.plan_index

PO = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
# A plan that adds no unit: the same text at the merge base and at the pushed head the PR opens at.
PLAN_TEXT = """\
version: 1
work_units:
  - id: spec-login
    flow: quick
    path: .ai-aftifacts/specs/spec-login/SPEC.md
    reason: One small requirement.
stories: []
"""
PLAN_FILES = {f"origin/plan/epic-2:{PLAN_INDEX}": PLAN_TEXT, f"base:{PLAN_INDEX}": PLAN_TEXT}


def _controller(tmp_path):
    worktree = tmp_path / "po"
    git = FakeGit(
        repositories={worktree},
        refs={"HEAD": "c9", "refs/heads/plan/epic-2": "c9"},
        files=PLAN_FILES,
    )
    github = FakeGitHub()
    sessions = FakeSessions((make_session("po", Role.PO, "sid", 4321, display_name="Nahida"),))
    return GithubWritesController(
        PushOwnBranchUseCase(git, FakeAppToken(), Path(tmp_path), FakeRecords(), main_branch=MainBranch()),
        OpenPrUseCase(
            github,
            sessions,
            git,
            Path(tmp_path),
            FakeConfig(),
            FakeSnapshots(),
            YamlPlanRepository(tmp_path / "merge", PyYamlParser(), JsonschemaValidator()),
            main_branch=MainBranch(),
            app_token=FakeAppToken(),
        ),
        PostCommentUseCase(github, sessions, FakeRecords(), FakeConfig()),
        OpenIssueUseCase(github, sessions, FakeConfig()),
        ShowPrUseCase(github),
        ClosePrUseCase(github, sessions, FakeRecords(), FakeConfig()),
    )


def test_should_answer_the_pushed_branch_and_its_commit_when_the_push_method_runs(tmp_path):
    # Arrange
    target = _controller(tmp_path)

    # Act
    response = target.agent_push(PO, {"request_id": "po:push:1", "branch": "plan/epic-2"})

    # Assert
    assert (response.to_dict()["status"], response.data) == ("ok", {"branch": "plan/epic-2", "sha": "c9"})


def test_should_answer_the_pull_request_and_its_base_when_the_pr_method_runs(tmp_path):
    # Arrange
    target = _controller(tmp_path)

    # Act
    response = target.agent_pr_open(
        PO,
        {
            "request_id": "po:pr:epic-2",
            "kind": "plan",
            "branch": "plan/epic-2",
            "title": "Epic 2 plan",
            "summary": "Four Stories.",
            "body": "Detail.",
        },
    )

    # Assert
    assert response.data == {
        "pr": 42,
        "url": "https://github.com/acme/shop/pull/42",
        "base": "staging",
    }


def test_should_answer_the_comment_when_the_comment_method_runs(tmp_path):
    # Arrange
    target = _controller(tmp_path)

    # Act
    response = target.agent_comment(
        PO, {"request_id": "po:comment:42", "target": "pr", "number": 42, "text": "A point."}
    )

    # Assert
    assert response.data == {
        "comment_id": 1003,
        "url": "https://github.com/acme/shop/pull/42#discussion_r1003",
    }


def test_should_answer_the_issue_when_the_issue_method_runs(tmp_path):
    # Arrange
    target = _controller(tmp_path)

    # Act
    response = target.agent_issue_open(
        PO, {"request_id": "po:issue:1", "title": "A decision", "body": "The reasons."}
    )

    # Assert
    assert response.data == {"issue": 60, "url": "https://github.com/acme/shop/issues/60"}


def test_should_answer_the_head_and_the_text_when_the_show_method_runs(tmp_path):
    # Arrange
    target = _controller(tmp_path)

    # Act
    response = target.agent_pr_show(PO, {"number": 42})

    # Assert
    assert response.data["pr"] == 42
    assert {"head_sha", "base", "body"} <= set(response.data)


def test_should_answer_the_closed_pr_when_the_close_method_runs(tmp_path):
    # Arrange
    target = _controller(tmp_path)
    params = {"request_id": "po:close:42", "number": 42, "reason": "A newer plan replaced it."}

    # Act
    response = target.agent_pr_close(PO, params)

    # Assert
    assert response.data == {"pr": 42, "url": "https://github.com/acme/shop/pull/42"}
