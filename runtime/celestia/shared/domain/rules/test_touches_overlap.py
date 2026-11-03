import pytest

from celestia.shared.domain.rules.touches_overlap import any_overlap, touches_overlap


@pytest.mark.parametrize(
    ("left", "right", "expected"),
    [
        ("src/auth/**", "src/auth/login.py", True),
        ("src/auth/**", "src/auth/**", True),
        ("src/auth/**", "src/db/**", False),
        ("docs/**", "docs/readme.md", True),
        ("src/*.py", "src/app.py", True),
        ("src/*.py", "src/auth/app.py", False),
        ("src/**/test_*.py", "src/auth/test_login.py", True),
        # `src/auth/login.py` read as a folder holds `src/auth/login.py/test_a.py`, which the glob names.
        ("src/**/test_*.py", "src/auth/login.py", True),
        ("src/**", "src", True),
        ("**", "docs/wiki/page.md", True),
        ("src/auth/login.py", "src/auth/login.py", True),
        ("src/auth/login.py", "src/auth/logout.py", False),
        ("src/auth/**", "src/auth", True),
        # Two globs meet when one string satisfies both, so neither has to be concrete.
        ("src/*.py", "src/test_*", True),
        ("src/test_*.py", "src/*_login.py", True),
        ("src/*.py", "src/*.ts", False),
        ("src/auth/app/login.py", "src/**/login.py", True),
        ("src/auth/login.py", "src/**", True),
        # A directory entry covers its subtree, and `.` names this tree.
        ("src/auth/", "src/auth/login.py", True),
        ("src/auth/", "src/auth", True),
        ("docs/*/", "docs/api/x.md", True),
        ("docs/*/", "docs/*/x.md", True),
        ("./src/auth/**", "src/auth/login.py", True),
        ("src//auth//**", "src/auth/login.py", True),
        # A bare folder name covers its subtree; a pattern that names entries does not.
        ("./src/auth", "src/auth/login.py", True),
        ("src/auth", "src/auth/deep/login.py", True),
        ("src/auth", "src/author/login.py", False),
        ("src/.*", "src/auth/login.py", False),
        ("src/.*", "src/.env", True),
        ("src/auth/login.py", "src/auth", True),
        # A folder also meets a glob whose `**` sits above it.
        ("src/auth", "src/**/x.py", True),
        ("src/**/x.py", "src/auth", True),
        ("runtime/celestia/modules/story", "runtime/**/*.py", True),
    ],
)
def test_should_name_whether_two_touches_globs_share_a_path_when_both_are_read(left, right, expected):
    # Arrange
    target = touches_overlap

    # Act
    answer = target(left, right)

    # Assert
    assert answer is expected


@pytest.mark.parametrize(
    ("left", "right", "expected"),
    [
        (("src/auth/**",), ("src/db/**",), False),
        (("docs/**", "src/auth/**"), ("src/auth/login.py",), True),
        ((), ("src/auth/**",), False),
        (("src/**",), (), False),
    ],
)
def test_should_name_whether_two_touches_lists_share_a_path_when_each_glob_is_read(left, right, expected):
    # Arrange
    target = any_overlap

    # Act
    answer = target(left, right)

    # Assert
    assert answer is expected
