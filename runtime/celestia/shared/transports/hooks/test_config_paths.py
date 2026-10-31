import pytest

from celestia.shared.domain.types.guard_paths import GuardPaths
from celestia.shared.transports.hooks.config_paths import DEFAULT_WIKI_PATH, guard_paths
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

FACTORY_TOML = """budget_usd_per_day = 25
user_priorities_path = "docs/priorities.md"
factory_wiki_path = "docs/wiki/"
"""


def _config(tmp_path, text=FACTORY_TOML):
    (tmp_path / "factory.toml").write_text(text, encoding="utf-8")
    return tmp_path


def test_should_read_both_paths_when_the_file_names_them(tmp_path):
    # Arrange
    directory = _config(tmp_path)

    # Act
    paths = guard_paths(directory)

    # Assert
    assert paths == GuardPaths("docs/priorities.md", "docs/wiki/")


def test_should_take_the_defaults_when_the_file_leaves_the_keys_out(tmp_path):
    # Arrange
    directory = _config(tmp_path, "budget_usd_per_day = 25\n")

    # Act
    paths = guard_paths(directory)

    # Assert
    assert paths == GuardPaths("", DEFAULT_WIKI_PATH)


def test_should_read_the_defaults_when_the_file_holds_no_key(tmp_path):
    # Arrange
    directory = _config(tmp_path, "budget_usd_per_day = 25\n")

    # Act
    paths = guard_paths(directory)

    # Assert
    assert paths == GuardPaths("", DEFAULT_WIKI_PATH)


def test_should_raise_cf608_when_the_file_is_not_toml(tmp_path):
    # Arrange
    directory = _config(tmp_path, "not toml [[[")

    # Act
    act = lambda: guard_paths(directory)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.CONFIG_INVALID


def test_should_raise_cf608_when_the_file_is_missing(tmp_path):
    # Arrange
    directory = tmp_path

    # Act
    act = lambda: guard_paths(directory)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.CONFIG_INVALID


def test_should_ignore_a_key_that_is_not_a_string_and_keep_its_default(tmp_path):
    # Arrange
    directory = _config(tmp_path, "user_priorities_path = 3\nfactory_wiki_path = 4\n")

    # Act
    paths = guard_paths(directory)

    # Assert
    assert paths == GuardPaths("", DEFAULT_WIKI_PATH)
