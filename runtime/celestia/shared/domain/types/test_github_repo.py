from celestia.shared.domain.types.github_repo import GitHubRepo


def test_should_join_owner_and_name_when_slug_and_url_are_read():
    # Arrange
    target = GitHubRepo("acme", "shop")

    # Act
    result = (target.slug, target.url)

    # Assert
    assert result == ("acme-shop", "https://github.com/acme/shop.git")
