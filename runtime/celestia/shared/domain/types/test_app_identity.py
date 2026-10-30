from celestia.shared.domain.types.app_identity import AppIdentity


def test_should_give_the_bot_noreply_address_when_author_is_read():
    # Arrange
    target = AppIdentity("celestia-factory", 41898282)

    # Act
    result = (target.author_name, target.author_email)

    # Assert
    assert result == (
        "celestia-factory[bot]",
        "41898282+celestia-factory[bot]@users.noreply.github.com",
    )
