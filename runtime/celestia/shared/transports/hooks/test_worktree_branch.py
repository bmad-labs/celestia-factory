from pathlib import Path

import pytest

from celestia.shared.transports.hooks import worktree_branch

GITDIR_HEAD = "ref: refs/heads/setup/ci-workflow\n"


def _clone(worktree: Path, head: str) -> Path:
    (worktree / ".git").mkdir(parents=True)
    (worktree / ".git" / "HEAD").write_text(head, encoding="utf-8")
    return worktree


@pytest.mark.parametrize(
    ("head", "expected"),
    [
        ("ref: refs/heads/setup/ci-workflow\n", "setup/ci-workflow"),
        ("ref: refs/heads/story/3-4-setup-stories-first\n", "story/3-4-setup-stories-first"),
        ("9f2c1b7e4a6d8c0b3e5f7a9c1d3e5f7a9b1c3d5e\n", ""),
    ],
)
def test_should_answer_the_branch_when_the_worktree_head_names_one(tmp_path, head, expected):
    # Arrange
    worktree = _clone(tmp_path / "work" / "dev", head)

    # Act
    branch = worktree_branch.read(worktree)

    # Assert
    assert branch == expected


def test_should_follow_the_gitdir_pointer_when_the_worktree_is_linked(tmp_path):
    # Arrange
    gitdir = tmp_path / "gate" / ".git" / "worktrees" / "dev"
    gitdir.mkdir(parents=True)
    (gitdir / "HEAD").write_text(GITDIR_HEAD, encoding="utf-8")
    worktree = tmp_path / "work" / "dev"
    worktree.mkdir(parents=True)
    (worktree / ".git").write_text(f"gitdir: {gitdir}\n", encoding="utf-8")

    # Act
    branch = worktree_branch.read(worktree)

    # Assert
    assert branch == "setup/ci-workflow"


def test_should_answer_no_branch_when_the_worktree_has_no_git(tmp_path):
    # Arrange
    worktree = tmp_path / "work" / "dev"
    worktree.mkdir(parents=True)

    # Act
    branch = worktree_branch.read(worktree)

    # Assert
    assert branch == ""


def test_should_answer_no_branch_when_the_gitdir_pointer_is_not_a_pointer(tmp_path):
    # Arrange
    worktree = tmp_path / "work" / "dev"
    worktree.mkdir(parents=True)
    (worktree / ".git").write_text("not a pointer\n", encoding="utf-8")

    # Act
    branch = worktree_branch.read(worktree)

    # Assert
    assert branch == ""


def test_should_read_the_worktree_branch_when_the_cwd_is_a_subdirectory(tmp_path):
    # Arrange
    worktree = _clone(tmp_path / "work" / "dev", GITDIR_HEAD)
    cwd = worktree / ".ai-aftifacts" / "planning-artifacts"
    cwd.mkdir(parents=True)

    # Act
    branch = worktree_branch.read(cwd)

    # Assert
    assert branch == "setup/ci-workflow"


def test_should_answer_no_branch_when_the_cwd_is_a_subdirectory_of_no_repository(tmp_path):
    # Arrange
    cwd = tmp_path / "work" / "dev" / ".ai-aftifacts"
    cwd.mkdir(parents=True)

    # Act
    branch = worktree_branch.read(cwd)

    # Assert
    assert branch == ""
