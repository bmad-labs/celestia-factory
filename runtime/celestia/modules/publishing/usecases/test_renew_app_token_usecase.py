from celestia.modules.publishing.usecases.renew_app_token_usecase import RenewAppTokenUseCase


def test_should_mint_a_new_token_when_the_token_timer_fires(mock_app_token):
    # Arrange
    target = RenewAppTokenUseCase(mock_app_token)

    # Act
    result = target.execute()

    # Assert
    assert result.action == "token-renewed"
    assert mock_app_token.calls == ["renew"]
