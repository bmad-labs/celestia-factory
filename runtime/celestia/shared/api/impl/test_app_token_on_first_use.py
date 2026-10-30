import dataclasses

import pytest

from celestia.modules.control.usecases.fakes import FakeConfig
from celestia.modules.publishing.usecases.fakes import IDENTITY, FakeAppToken
from celestia.shared.api.impl.app_token_on_first_use import AppTokenOnFirstUse
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


@pytest.fixture
def builds():
    built = []

    def build(config):
        built.append((config.factory.github_app_id, config.factory.github_installation_id))
        return FakeAppToken()

    build.built = built
    return build


def test_should_build_nothing_when_no_token_is_asked(config, builds):
    # Arrange
    mock_config = FakeConfig(config)

    # Act
    AppTokenOnFirstUse(mock_config, builds)

    # Assert
    assert builds.built == []


def test_should_build_once_and_reuse_the_api_when_the_app_ids_stay(config, builds):
    # Arrange
    target = AppTokenOnFirstUse(FakeConfig(config), builds)

    # Act
    result = [target.current(), target.renew(), target.current(), target.identity()]

    # Assert
    assert result == ["token1", "token2", "token2", IDENTITY]
    assert builds.built == [(123456, 7890)]


def test_should_build_again_when_the_installation_id_changes(config, builds):
    # Arrange
    mock_config = FakeConfig(config)
    target = AppTokenOnFirstUse(mock_config, builds)
    target.current()
    mock_config.config = dataclasses.replace(
        config, factory=dataclasses.replace(config.factory, github_installation_id=999)
    )

    # Act
    target.current()

    # Assert
    assert builds.built == [(123456, 7890), (123456, 999)]


def test_should_build_once_the_config_is_fixed_when_it_was_invalid_at_first(config, builds):
    # Arrange
    mock_config = FakeConfig(error=FactoryError(ErrorCode.CONFIG_MISSING, "budget_usd_per_day"))
    target = AppTokenOnFirstUse(mock_config, builds)
    with pytest.raises(FactoryError):
        target.current()
    mock_config.config, mock_config.error = config, None

    # Act
    result = target.current()

    # Assert
    assert result == "token1"
    assert builds.built == [(123456, 7890)]
