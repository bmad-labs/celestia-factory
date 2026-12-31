from pathlib import Path

import pytest

from celestia.modules.control.usecases.fakes import FakeSnapshots
from celestia.modules.delivery.usecases.fakes import FakeRecords
from celestia.modules.github_writes.github_writes_controller import GithubWritesController
from celestia.modules.github_writes.github_writes_module import rpc_methods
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
from celestia.shared.files.repositories.yaml_plan_repository import YamlPlanRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


def _controller(tmp_path):
    git = FakeGit(
        repositories={tmp_path / "po"},
        refs={"HEAD": "c9", "refs/heads/plan/epic-2": "c9"},
    )
    github = FakeGitHub()
    sessions = FakeSessions((make_session("po", Role.PO, "sid", 4321),))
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


def test_should_hold_the_six_github_commands_when_the_module_is_read(tmp_path):
    # Arrange
    target = _controller(tmp_path)

    # Act
    methods = rpc_methods(target)

    # Assert
    assert list(methods) == [
        "agent.push",
        "agent.pr.open",
        "agent.pr.show",
        "agent.pr.close",
        "agent.comment",
        "agent.issue.open",
    ]


@pytest.mark.parametrize(
    ("method", "params"),
    [
        ("agent.push", {"request_id": "x", "branch": "plan/epic-2"}),
        (
            "agent.pr.open",
            {
                "request_id": "x",
                "kind": "plan",
                "branch": "plan/epic-2",
                "title": "Plan",
                "summary": "s",
                "body": "b",
            },
        ),
        ("agent.comment", {"request_id": "x", "target": "pr", "number": 42, "text": "t"}),
        ("agent.pr.close", {"request_id": "x", "number": 42, "reason": "r"}),
        ("agent.issue.open", {"request_id": "x", "title": "t", "body": "b"}),
    ],
)
def test_should_refuse_the_user_when_a_github_command_runs_outside_a_session(tmp_path, method, params):
    # Arrange
    controller = _controller(tmp_path)
    run = rpc_methods(controller)[method]

    # Act
    act = lambda: run(Caller(), params)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY
