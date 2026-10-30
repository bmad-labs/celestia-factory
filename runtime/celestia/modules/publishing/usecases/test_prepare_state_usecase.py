from pathlib import Path

from celestia.modules.publishing.usecases.fakes import IDENTITY, FakeGit, token_refused
from celestia.modules.publishing.usecases.prepare_state_usecase import PrepareStateUseCase
from celestia.shared.domain.types.github_repo import GitHubRepo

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
