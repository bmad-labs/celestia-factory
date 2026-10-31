from pathlib import Path

import pytest

from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.session_marker import factory_worktree, marker_allows

SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
CELESTIA_ROOT = Path("/Users/u/.celestia")


@pytest.mark.parametrize(
    ("env_marker", "registered_marker", "expected"),
    [
        ("n-1", "n-1", True),
        ("n-1", "n-2", False),
        ("n-1", None, True),
        ("", "n-1", False),
        ("", None, False),
        (None, "n-1", False),
        (None, None, False),
    ],
)
def test_should_answer_whether_the_marker_allows_the_session_when_one_is_checked(
    env_marker, registered_marker, expected
):
    # Arrange
    entry = (
        None
        if registered_marker is None
        else make_session("po", Role.PO, SESSION, 1001, marker=registered_marker)
    )

    # Act
    result = marker_allows(env_marker, entry)

    # Assert
    assert result is expected


@pytest.mark.parametrize(
    ("cwd", "expected"),
    [
        ("/Users/u/.celestia/acme-shop/work/po", True),
        ("/Users/u/.celestia/acme-shop/work/lab-1/story-1-2", True),
        ("/Users/u/.celestia/acme-shop/work", True),
        ("/Users/u/.celestia/acme-shop/work/", True),
        ("/Users/u/.celestia/acme-shop/worktrees/po", False),
        ("/Users/u/.celestia/acme-shop", False),
        ("/Users/u/.celestia/acme-shop/gate/state", False),
        ("/Users/u/work/acme-shop", False),
        ("/Users/u/.celestia/tools/claude/2.1.308", False),
        ("/Users/u/.celestia/other-shop/work/po", True),
    ],
)
def test_should_answer_whether_the_folder_is_a_factory_worktree_when_one_is_checked(cwd, expected):
    # Arrange
    celestia_root = CELESTIA_ROOT

    # Act
    result = factory_worktree(cwd, celestia_root)

    # Assert
    assert result is expected


@pytest.mark.parametrize("cwd", ["/Users/U/.CELESTIA/Acme-Shop/Work/PO"])
def test_should_match_a_worktree_ignoring_case_when_apfs_does(cwd):
    # Arrange
    celestia_root = CELESTIA_ROOT

    # Act
    result = factory_worktree(cwd, celestia_root)

    # Assert
    assert result is True
