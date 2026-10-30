from pathlib import Path

import pytest

from celestia.modules.delivery.commands.handlers.sync_staging_handler import SyncStagingHandler
from celestia.modules.delivery.commands.sync_staging_command import SyncStagingCommand
from celestia.modules.publishing.usecases.fakes import (
    IDENTITY,
    FakeAppToken,
    FakeGit,
    push_rejected,
    token_refused,
)
from celestia.shared.api.impl.git_cli_api import GitCliApi
from celestia.shared.api.impl.git_test_repos import make_origin, push_change, run_git
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

URL = "https://github.com/acme/shop.git"
GATE = Path("/home/.celestia/acme-shop/gate")
MERGE = GATE / "merge"
STAGING_REF = "refs/remotes/origin/staging"
MAIN_REF = "refs/remotes/origin/main"


def test_should_clone_and_merge_main_from_main_when_origin_has_no_staging():
    # Arrange
    mock_git = FakeGit(refs={MAIN_REF: "m1", "HEAD": "m1"})
    target = SyncStagingHandler(mock_git, FakeAppToken(), URL, GATE)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert mock_git.calls == [
        ("clone", URL, GATE, "token1"),
        ("fetch", GATE, "token1"),
        ("worktree_prune", GATE),
        ("worktree_add_detached", GATE, MERGE, "origin/main"),
        ("merge", MERGE, "origin/main", IDENTITY),
        ("push", "staging", "token1"),
    ]


def test_should_reset_the_merge_worktree_and_push_nothing_when_staging_already_holds_main():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: "m1", STAGING_REF: "s1", "HEAD": "s1"})
    target = SyncStagingHandler(mock_git, FakeAppToken(), URL, GATE)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert mock_git.calls == [
        ("fetch", GATE, "token1"),
        ("reset_hard", MERGE, "origin/staging"),
        ("merge", MERGE, "origin/main", IDENTITY),
    ]


def test_should_raise_cf609_naming_the_files_and_push_nothing_when_the_merge_conflicts():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: "m1", STAGING_REF: "s1", "HEAD": "s1"})
    mock_git.conflicts = ["src/app.py", "README.md"]
    target = SyncStagingHandler(mock_git, FakeAppToken(), URL, GATE)

    # Act
    act = lambda: target.execute(SyncStagingCommand())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.STAGING_CONFLICT
    assert "both changed src/app.py, README.md" in raised.value.message
    assert not any(call[0] == "push" for call in mock_git.calls)


def test_should_renew_the_token_once_when_github_refuses_the_push():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: "m1", STAGING_REF: "s1", "HEAD": "s2"})
    mock_git.failures["push"] = [token_refused()]
    mock_app_token = FakeAppToken()
    target = SyncStagingHandler(mock_git, mock_app_token, URL, GATE)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert [call for call in mock_git.calls if call[0] == "push"] == [
        ("push", "staging", "token1"),
        ("push", "staging", "token2"),
    ]


def test_should_add_the_merge_worktree_at_staging_when_the_gate_exists_and_merge_was_deleted():
    # Arrange
    mock_git = FakeGit(repositories={GATE}, refs={MAIN_REF: "m1", STAGING_REF: "s1", "HEAD": "s1"})
    target = SyncStagingHandler(mock_git, FakeAppToken(), URL, GATE)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert mock_git.calls == [
        ("fetch", GATE, "token1"),
        ("worktree_prune", GATE),
        ("worktree_add_detached", GATE, MERGE, "origin/staging"),
        ("merge", MERGE, "origin/main", IDENTITY),
    ]


def test_should_refuse_with_cf604_and_merge_nothing_when_origin_has_no_main():
    # Arrange
    mock_git = FakeGit(repositories={GATE}, refs={"refs/remotes/origin/master": "x1"})
    target = SyncStagingHandler(mock_git, FakeAppToken(), URL, GATE)

    # Act
    act = lambda: target.execute(SyncStagingCommand())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.CONFIG_MISSING
    assert raised.value.message == "origin has no `main` branch; push `main` and start again"
    assert mock_git.calls == [("fetch", GATE, "token1")]


def test_should_fetch_merge_and_push_again_once_when_someone_pushed_staging_first():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: "m1", STAGING_REF: "s1", "HEAD": "s2"})
    mock_git.failures["push"] = [push_rejected()]
    target = SyncStagingHandler(mock_git, FakeAppToken(), URL, GATE)

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert mock_git.calls[-5:] == [
        ("push", "staging", "token1"),
        ("fetch", GATE, "token1"),
        ("reset_hard", MERGE, "origin/staging"),
        ("merge", MERGE, "origin/main", IDENTITY),
        ("push", "staging", "token1"),
    ]


def test_should_raise_cf503_when_the_staging_push_is_rejected_twice():
    # Arrange
    mock_git = FakeGit(repositories={GATE, MERGE}, refs={MAIN_REF: "m1", STAGING_REF: "s1", "HEAD": "s2"})
    mock_git.failures["push"] = [push_rejected(), push_rejected()]
    target = SyncStagingHandler(mock_git, FakeAppToken(), URL, GATE)

    # Act
    act = lambda: target.execute(SyncStagingCommand())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.PUSH_REJECTED
    assert [call[0] for call in mock_git.calls].count("push") == 2


@pytest.fixture
def origin(tmp_path):
    return make_origin(tmp_path)


def test_should_create_staging_from_main_on_origin_when_it_is_absent(tmp_path, origin):
    # Arrange
    target = SyncStagingHandler(GitCliApi(), FakeAppToken(), str(origin), tmp_path / "gate")

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    assert run_git("rev-parse", "staging", cwd=origin) == run_git("rev-parse", "main", cwd=origin)


def test_should_merge_main_into_staging_as_the_bot_when_both_moved(tmp_path, origin):
    # Arrange
    staging = push_change(origin, "staging", "story.txt", "built\n", tmp_path / "s")
    main = push_change(origin, "main", "intent.md", "new intent\n", tmp_path / "m")
    target = SyncStagingHandler(GitCliApi(), FakeAppToken(), str(origin), tmp_path / "gate")

    # Act
    target.execute(SyncStagingCommand())

    # Assert
    parents = run_git("log", "-1", "--format=%P|%an", "staging", cwd=origin).strip()
    assert parents == f"{staging} {main}|celestia-factory[bot]"


def test_should_abort_and_leave_origin_staging_when_main_and_staging_change_one_line(tmp_path, origin):
    # Arrange
    staging = push_change(origin, "staging", "README.md", "staging\n", tmp_path / "s")
    push_change(origin, "main", "README.md", "main\n", tmp_path / "m")
    gate = tmp_path / "gate"
    target = SyncStagingHandler(GitCliApi(), FakeAppToken(), str(origin), gate)

    # Act
    act = lambda: target.execute(SyncStagingCommand())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.STAGING_CONFLICT
    assert "README.md" in raised.value.message
    assert run_git("rev-parse", "staging", cwd=origin).strip() == staging
    assert run_git("status", "--porcelain", cwd=gate / "merge") == ""
