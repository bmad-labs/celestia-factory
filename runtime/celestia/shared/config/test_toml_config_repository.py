import pytest

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.config.fakes import install_config, set_key
from celestia.shared.config.toml_config_repository import TomlConfigRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


def test_should_read_the_files_again_when_load_is_called_after_a_fix(tmp_path):
    # Arrange
    directory = install_config(tmp_path / "config", "node")
    set_key(directory, "budget_usd_per_day", '""')
    target = TomlConfigRepository(directory, JsonschemaValidator())
    with pytest.raises(FactoryError):
        target.load()
    set_key(directory, "budget_usd_per_day", "30")

    # Act
    result = target.load()

    # Assert
    assert result.factory.budget_usd_per_day == 30


@pytest.mark.parametrize(
    ("key", "value", "code"),
    [
        ("budget_usd_per_day", '""', ErrorCode.CONFIG_MISSING),
        ("max_labs", '"five"', ErrorCode.CONFIG_INVALID),
    ],
)
def test_should_raise_the_config_code_with_the_key_when_a_setting_is_wrong(tmp_path, key, value, code):
    # Arrange
    directory = install_config(tmp_path / "config", "node")
    set_key(directory, key, value)
    target = TomlConfigRepository(directory, JsonschemaValidator())

    # Act
    act = target.load

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is code
    assert key in raised.value.message
