import pytest

from celestia.shared.domain.types.main_branch import MainBranch


def test_should_name_main_and_origin_main_when_no_name_is_given():
    # Arrange
    target = MainBranch()

    # Act
    result = (target.name, target.remote, target.remote_ref, str(target))

    # Assert
    assert result == ("main", "origin/main", "refs/remotes/origin/main", "main")


@pytest.mark.parametrize(
    "name", ["main", "idea/x", "release-2.0", "team/idea/x_1", "Main", "planning", "factory-x", "stagingx"]
)
def test_should_keep_the_name_when_it_is_a_product_branch(name):
    # Arrange
    target = MainBranch

    # Act
    result = target(name)

    # Assert
    assert result.remote == f"origin/{name}"


@pytest.mark.parametrize(
    "name",
    [
        "",
        "-x",
        "a..b",
        "a b",
        "a/",
        "/a",
        "a//b",
        ".hidden",
        "a/.b",
        "a.",
        "a.lock",
        "a.lock/b",
        "a~1",
        "a^",
        "a:b",
        "a?",
        "a*",
        "a[b",
        "a\\b",
        "a@{1}",
        'a"b',
        "a\nb",
        "HEAD",
        "staging",
        "factory/state",
        "plan/a",
        "retro/a",
        "setup/a",
        "story/1-2-a",
        "blueprint/a",
        "proposal/a",
        "wiki/2026-12-18",
        "factory",
        "story",
        "setup",
        "plan",
        "retro",
        "blueprint",
        "proposal",
        "wiki",
        "staging/x",
        "factory/state/x",
        "HEAD/x",
        "Staging",
        "PLAN/x",
        "Factory/State",
        "head",
    ],
)
def test_should_raise_value_error_when_the_name_cannot_be_the_main_branch(name):
    # Arrange
    target = MainBranch

    # Act
    act = lambda: target(name)

    # Assert
    with pytest.raises(ValueError):
        act()
