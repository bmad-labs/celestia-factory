import pytest

from celestia.modules.control.usecases.fakes import FakeAppEnv, FakeConfig, FakeKeychain
from celestia.modules.control.usecases.load_app_environment_usecase import (
    LoadAppEnvironmentUseCase,
)
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.config.fakes import install_config, set_key
from celestia.shared.config.load_config import load_config
from celestia.shared.files.repositories.file_app_env_repository import FileAppEnvRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

SLUG = "acme-shop"
SERVICE = "celestia.acme-shop.app-env"


def _config(tmp_path, keys):
    """The installed default config, with `app_env_keys` set to `keys`."""
    directory = install_config(tmp_path / "config", "node")
    set_key(directory, "app_env_keys", "[" + ", ".join(f'"{key}"' for key in keys) + "]")
    return load_config(directory, JsonschemaValidator())


def _target(config, keychain, app_env) -> LoadAppEnvironmentUseCase:
    return LoadAppEnvironmentUseCase(FakeConfig(config), keychain, app_env, SLUG)


def test_should_write_every_value_when_every_key_is_in_the_keychain(tmp_path):
    # Arrange
    keychain = FakeKeychain(
        {(SERVICE, "DATABASE_URL"): "postgres://shop", (SERVICE, "REDIS_URL"): "redis://localhost"}
    )
    app_env = FakeAppEnv()
    target = _target(_config(tmp_path, ["DATABASE_URL", "REDIS_URL"]), keychain, app_env)

    # Act
    target.execute()

    # Assert
    assert app_env.written == [{"DATABASE_URL": "postgres://shop", "REDIS_URL": "redis://localhost"}]
    assert app_env.clears == 1


def test_should_read_each_item_with_the_key_as_its_account_when_the_keys_are_loaded(tmp_path):
    # Arrange
    keychain = FakeKeychain({(SERVICE, "DATABASE_URL"): "postgres://shop"})
    target = _target(_config(tmp_path, ["DATABASE_URL"]), keychain, FakeAppEnv())

    # Act
    target.execute()

    # Assert
    assert keychain.reads == [("celestia.acme-shop.app-env", "DATABASE_URL")]


@pytest.mark.parametrize("missing", ["DATABASE_URL", "REDIS_URL"])
def test_should_refuse_cf604_naming_the_key_and_write_nothing_when_an_item_is_missing(tmp_path, missing):
    # Arrange
    items = {(SERVICE, "DATABASE_URL"): "postgres://shop", (SERVICE, "REDIS_URL"): "redis://localhost"}
    del items[(SERVICE, missing)]
    app_env = FakeAppEnv()
    target = _target(_config(tmp_path, ["DATABASE_URL", "REDIS_URL"]), FakeKeychain(items), app_env)

    # Act
    act = lambda: target.execute()

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, missing in refused.value.message, app_env.written) == (
        ErrorCode.CONFIG_MISSING,
        True,
        [],
    )


@pytest.mark.parametrize("name", ["DB URL", "$(touch /tmp/pwned)", "database_url", "2DB"])
def test_should_refuse_cf608_naming_the_entry_and_read_nothing_when_a_key_is_not_a_name(tmp_path, name):
    # Arrange
    keychain = FakeKeychain({(SERVICE, name): "value"})
    app_env = FakeAppEnv()
    target = _target(_config(tmp_path, [name]), keychain, app_env)

    # Act
    act = lambda: target.execute()

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, name in refused.value.message, keychain.reads, app_env.written) == (
        ErrorCode.CONFIG_INVALID,
        True,
        [],
        [],
    )


def test_should_remove_the_stale_file_before_a_missing_key_refuses_the_start(tmp_path):
    # Arrange
    path = tmp_path / "secrets" / "app.env"
    app_env = FileAppEnvRepository(path)
    app_env.write({"DATABASE_URL": "stale"})
    target = _target(_config(tmp_path, ["DATABASE_URL"]), FakeKeychain(), app_env)

    # Act
    act = lambda: target.execute()

    # Assert
    with pytest.raises(FactoryError):
        act()
    assert path.exists() is False


def test_should_remove_a_stale_file_when_the_key_list_is_empty(tmp_path):
    # Arrange
    app_env = FakeAppEnv()
    target = _target(_config(tmp_path, []), FakeKeychain(), app_env)

    # Act
    target.execute()

    # Assert
    assert (app_env.clears, app_env.written) == (1, [])


def test_should_keep_the_keychains_own_message_when_an_item_cannot_be_read(tmp_path):
    # Arrange
    error = FactoryError(ErrorCode.CONFIG_MISSING, "keychain item DATABASE_URL cannot be read: locked")
    app_env = FakeAppEnv()
    target = _target(_config(tmp_path, ["DATABASE_URL"]), FakeKeychain(error=error), app_env)

    # Act
    act = lambda: target.execute()

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.message, app_env.written) == (error.message, [])
