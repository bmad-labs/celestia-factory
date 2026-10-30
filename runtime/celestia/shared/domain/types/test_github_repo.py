import pytest

from celestia.shared.domain.types.github_repo import GitHubRepo


def test_should_join_owner_and_name_when_slug_and_url_are_read():
    # Arrange
    target = GitHubRepo("acme", "shop")

    # Act
    result = (target.slug, target.url)

    # Assert
    assert result == ("acme-shop", "https://github.com/acme/shop.git")


@pytest.mark.parametrize(
    "url",
    [
        "https://github.com/acme/shop.git",
        "https://github.com/acme/shop",
        "https://github.com/acme/shop/",
        "https://user@github.com/acme/shop.git",
        "https://x-access-token:secret@github.com/acme/shop.git",
        "git@github.com:acme/shop.git",
        "ssh://git@github.com/acme/shop.git",
        "git@github.com:acme/shop\n",
    ],
)
def test_should_read_owner_and_name_when_remote_url_is_github(url):
    # Arrange
    target = GitHubRepo.from_remote_url

    # Act
    result = target(url)

    # Assert
    assert result == GitHubRepo("acme", "shop")


@pytest.mark.parametrize(
    "url",
    [
        "https://gitlab.com/acme/shop.git",
        "git@github.com:acme.git",
        "/srv/shop.git",
        "https://github.com/../x",
    ],
)
def test_should_raise_value_error_when_remote_url_is_not_github(url):
    # Arrange
    target = GitHubRepo.from_remote_url

    # Act
    act = lambda: target(url)

    # Assert
    with pytest.raises(ValueError):
        act()


def test_should_read_owner_and_name_when_text_is_owner_slash_name():
    # Arrange
    target = GitHubRepo.parse

    # Act
    result = target("acme/shop")

    # Assert
    assert result == GitHubRepo("acme", "shop")
    assert str(result) == "acme/shop"


@pytest.mark.parametrize("text", ["acme-shop", "a/b/c", "../shop", "acme/.."])
def test_should_raise_value_error_when_text_is_not_owner_slash_name(text):
    # Arrange
    target = GitHubRepo.parse

    # Act
    act = lambda: target(text)

    # Assert
    with pytest.raises(ValueError):
        act()
