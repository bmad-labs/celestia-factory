from pathlib import Path

from celestia.shared.transports.cli.claude_pin import (
    DEFAULT_PIN,
    factory_toml,
    pin_from_toml,
    pin_of,
)

CONFIG = Path("/runtime/config")


def test_should_read_the_pin_when_factory_toml_names_one():
    # Arrange
    text = 'claude_code_version = "2.1.312"\nbudget_usd_per_day = 10\n'

    # Act
    result = pin_from_toml(text)

    # Assert
    assert result == "2.1.312"


def test_should_answer_nothing_when_the_pin_is_empty_or_the_file_is_broken():
    # Arrange
    empty = 'claude_code_version = ""\n'
    broken = "claude_code_version = [\n"

    # Act
    results = (pin_from_toml(empty), pin_from_toml(broken))

    # Assert
    assert results == (None, None)


def test_should_find_the_product_repo_config_when_the_cli_runs_in_a_subfolder(tmp_path):
    # Arrange
    config = tmp_path / ".factory-runtime" / "config"
    config.mkdir(parents=True)
    (config / "factory.toml").write_text('claude_code_version = "2.1.312"\n')
    subfolder = tmp_path / "src" / "deep"
    subfolder.mkdir(parents=True)

    # Act
    result = factory_toml(subfolder, CONFIG)

    # Assert
    assert result == config / "factory.toml"


def test_should_fall_back_to_the_runtime_default_when_the_repo_holds_no_config(tmp_path):
    # Arrange
    default = CONFIG / "factory.toml"

    # Act
    result = factory_toml(tmp_path, CONFIG)

    # Assert
    assert result == default


def test_should_answer_the_pinned_default_when_no_config_file_reads(tmp_path):
    # Arrange
    target = pin_of

    # Act
    result = target(tmp_path, tmp_path / "missing")

    # Assert
    assert result == DEFAULT_PIN
