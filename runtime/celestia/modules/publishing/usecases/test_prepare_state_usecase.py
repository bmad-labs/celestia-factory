from pathlib import Path

import pytest

from celestia.modules.publishing.usecases.fakes import IDENTITY, FakeGit, token_refused
from celestia.modules.publishing.usecases.prepare_state_usecase import PrepareStateUseCase
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

REPO = GitHubRepo("acme", "shop")
GATE = Path("/home/.celestia/acme-shop/gate")
STATE = GATE / "state"


def test_should_clone_and_start_a_root_branch_when_no_gate_clone_exists(mock_app_token):
    # Arrange
    mock_git = FakeGit()
    target = PrepareStateUseCase(mock_git, mock_app_token, REPO, GATE)

    # Act
    result = target.execute()

    # Assert
    assert result.action == "state-ready"
    assert mock_git.calls == [
        ("clone", "https://github.com/acme/shop.git", GATE, "token1"),
        ("exclude", GATE, "*.tmp"),
        ("fetch", GATE, "token1"),
        ("worktree_prune", GATE),
        ("create_root_branch", GATE, "factory/state", "factory state", IDENTITY),
        ("worktree_add", GATE, STATE, "factory/state", None),
    ]


def test_should_branch_from_origin_when_only_the_remote_state_branch_exists(mock_app_token):
    # Arrange
    mock_git = FakeGit(repositories={GATE}, refs={"refs/remotes/origin/factory/state": "abc"})
    target = PrepareStateUseCase(mock_git, mock_app_token, REPO, GATE)

    # Act
    target.execute()

    # Assert
    assert mock_git.calls[-1] == ("worktree_add", GATE, STATE, "factory/state", "origin/factory/state")
    assert not any(call[0] == "create_root_branch" for call in mock_git.calls)


def test_should_check_out_the_local_branch_when_it_exists(mock_app_token):
    # Arrange
    refs = {"refs/heads/factory/state": "abc", "refs/remotes/origin/factory/state": "abc"}
    mock_git = FakeGit(repositories={GATE}, refs=refs)
    target = PrepareStateUseCase(mock_git, mock_app_token, REPO, GATE)

    # Act
    target.execute()

    # Assert
    assert mock_git.calls[-1] == ("worktree_add", GATE, STATE, "factory/state", None)


def test_should_only_exclude_temp_files_when_the_state_worktree_exists(mock_app_token):
    # Arrange
    mock_git = FakeGit(repositories={GATE, STATE})
    target = PrepareStateUseCase(mock_git, mock_app_token, REPO, GATE)

    # Act
    target.execute()

    # Assert
    assert mock_git.calls == [("exclude", GATE, "*.tmp")]
    assert mock_app_token.calls == []


def test_should_renew_the_token_once_when_github_refuses_the_clone(mock_app_token):
    # Arrange
    mock_git = FakeGit()
    mock_git.failures["clone"] = [token_refused()]
    target = PrepareStateUseCase(mock_git, mock_app_token, REPO, GATE)

    # Act
    target.execute()

    # Assert
    assert [call[3] for call in mock_git.calls if call[0] == "clone"] == ["token1", "token2"]


def test_should_keep_the_records_when_a_plain_state_folder_blocks_the_worktree(tmp_path, mock_app_token):
    # Arrange
    gate = tmp_path / "gate"
    state = gate / "state"
    record = state / ".factory" / "agents" / "po" / "sessions.jsonl"
    record.parent.mkdir(parents=True)
    record.write_text('{"kind":"session.started"}\n')
    target = PrepareStateUseCase(
        FakeGit(repositories={gate}, refs={"refs/heads/factory/state": "abc"}), mock_app_token, REPO, gate
    )

    # Act
    result = target.execute()

    # Assert
    assert result.action == "state-ready"
    assert record.is_file()
    assert not (gate / "state.pre-worktree").exists()


def test_should_put_the_records_back_when_the_worktree_cannot_be_made(tmp_path, mock_app_token):
    # Arrange
    gate = tmp_path / "gate"
    state = gate / "state"
    record = state / ".factory" / "agents" / "po" / "sessions.jsonl"
    record.parent.mkdir(parents=True)
    record.write_text('{"kind":"session.started"}\n')
    mock_git = FakeGit(repositories={gate}, refs={"refs/heads/factory/state": "abc"})
    mock_git.failures["worktree_add"] = [FactoryError(ErrorCode.UNKNOWN, "already exists")]
    target = PrepareStateUseCase(mock_git, mock_app_token, REPO, gate)

    # Act
    act = lambda: target.execute()

    # Assert
    with pytest.raises(FactoryError):
        act()
    assert record.is_file()
    assert not (gate / "state.pre-worktree").exists()
