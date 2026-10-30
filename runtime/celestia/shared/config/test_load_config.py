import dataclasses
import json
import re
import shutil
from pathlib import Path

import pytest

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.config.load_config import ConfigError, load_config
from celestia.shared.domain.enums.role import Role
from celestia.utils.error_codes import ErrorCode

REPO_ROOT = Path(__file__).resolve().parents[4]
INSTALLED_DEFAULTS = REPO_ROOT / "runtime" / "config"
PRESETS = REPO_ROOT / "installer" / "presets"
STACKS = json.loads((PRESETS / "stacks.json").read_text(encoding="utf-8"))
USER_KEYS = {
    "budget_usd_per_day": "25",
    "user_priorities_path": '"docs/priorities.md"',
    "user_github_login": '"octocat"',
    "github_app_id": "123456",
    "github_installation_id": "7890",
    "board_project_number": "3",
}
OPTIONAL_KEYS = [
    "max_labs",
    "active_term_set",
    "always_review",
    "app_start_command",
    "app_env_keys",
    "factory_wiki_path",
    "open_iterm_on_start",
    "allow_main_merge",
    "allow_production_deploy",
]


def _set_key(config_directory: Path, key: str, toml_value: str | None) -> None:
    """Replace the line of key in factory.toml, add it when absent, or remove it when toml_value is None."""
    path = config_directory / "factory.toml"
    text = path.read_text(encoding="utf-8")
    line = "" if toml_value is None else f"{key} = {toml_value}\n"
    text, count = re.subn(rf"^{re.escape(key)} = .*\n", line, text, flags=re.MULTILINE)
    if count == 0:
        text += line
    path.write_text(text, encoding="utf-8")


def _install(config_directory: Path, stack: str) -> Path:
    """Lay out config as the installer does for stack, with the 6 User keys filled."""
    shutil.copytree(
        INSTALLED_DEFAULTS, config_directory, ignore=shutil.ignore_patterns("*.py", "__pycache__")
    )
    shutil.copy(PRESETS / stack / "quality.toml", config_directory / "quality.toml")
    app_start_command = json.dumps(STACKS[stack]["app_start_command"])
    for key, value in {**USER_KEYS, "app_start_command": app_start_command}.items():
        _set_key(config_directory, key, value)
    return config_directory


@pytest.fixture
def node_config(tmp_path) -> Path:
    return _install(tmp_path / "config", "node")


def _load_error(config_directory: Path) -> ConfigError:
    with pytest.raises(ConfigError) as caught:
        load_config(config_directory, JsonschemaValidator())
    return caught.value


def test_should_return_a_frozen_config_when_the_installed_defaults_are_filled(node_config):
    # Arrange
    validator = JsonschemaValidator()

    # Act
    config = load_config(node_config, validator)

    # Assert
    assert config.factory.github_app_id == 123456
    assert config.factory.app_start_command == "npm run dev"
    assert set(config.profiles) == set(Role)
    assert config.profiles[Role.REVIEW_LEAD].max_age_hours is None
    assert config.profiles[Role.DEV].max_age_hours == 72
    assert config.term_set.display_name("po") == "Nahida"
    assert config.quality_checks[0].command == "npm run lint"
    coverage = config.quality_checks[2]
    assert (coverage.name, coverage.rule, coverage.threshold) == ("coverage-changed-lines", "min", 80)
    assert isinstance(config.factory.always_review, tuple)
    assert isinstance(config.factory.app_env_keys, tuple)
    with pytest.raises(dataclasses.FrozenInstanceError):
        config.factory.max_labs = 9  # type: ignore[misc]
    with pytest.raises(TypeError):
        config.profiles[Role.DEV] = config.profiles[Role.PO]  # type: ignore[index]
    with pytest.raises(TypeError):
        config.term_set.names["po"] = "Someone"  # type: ignore[index]


@pytest.mark.parametrize("stack", list(STACKS))
def test_should_load_with_the_preset_stack_settings_when_a_stack_is_installed(tmp_path, stack):
    # Arrange
    config_directory = _install(tmp_path / "config", stack)
    expected_app_start_command = STACKS[stack]["app_start_command"] or None

    # Act
    config = load_config(config_directory, JsonschemaValidator())

    # Assert
    assert config.factory.app_start_command == expected_app_start_command
    assert len(config.quality_checks) == 5
    assert all((check.command is None) == (stack == "other") for check in config.quality_checks)


def test_should_use_the_configuration_defaults_when_optional_keys_are_absent(node_config):
    # Arrange
    for key in OPTIONAL_KEYS:
        _set_key(node_config, key, None)

    # Act
    config = load_config(node_config, JsonschemaValidator())

    # Assert
    assert config.factory.max_labs == 5
    assert config.factory.active_term_set == "teyvat"
    assert config.factory.open_iterm_on_start is True
    assert config.factory.factory_wiki_path == "docs/wiki/"
    assert config.factory.always_review == ()
    assert config.factory.app_env_keys == ()
    assert config.factory.app_start_command is None


def test_should_mark_stack_settings_not_set_when_they_hold_only_spaces(node_config):
    # Arrange
    _set_key(node_config, "app_start_command", '"   "')
    quality = node_config / "quality.toml"
    quality.write_text(quality.read_text(encoding="utf-8").replace('"npm run lint"', '" "'))

    # Act
    config = load_config(node_config, JsonschemaValidator())

    # Assert
    assert config.factory.app_start_command is None
    assert config.quality_checks[0].command is None


def test_should_refuse_with_cf604_naming_the_key_when_a_required_key_is_empty(node_config):
    # Arrange
    _set_key(node_config, "github_app_id", '""')

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_MISSING
    assert "github_app_id" in error.message


def test_should_refuse_with_cf604_naming_the_key_when_a_required_key_holds_only_spaces(node_config):
    # Arrange
    _set_key(node_config, "user_github_login", '" "')

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_MISSING
    assert "user_github_login" in error.message


def test_should_refuse_with_cf604_naming_the_key_when_a_required_key_is_missing(node_config):
    # Arrange
    _set_key(node_config, "user_github_login", None)

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_MISSING
    assert "user_github_login" in error.message


def test_should_check_empty_keys_before_the_schema_when_a_key_is_empty_and_another_has_a_wrong_type(
    node_config,
):
    # Arrange
    _set_key(node_config, "board_project_number", '""')
    _set_key(node_config, "max_labs", '"five"')

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_MISSING
    assert "board_project_number" in error.message


@pytest.mark.parametrize(
    ("key", "toml_value"),
    [
        ("allow_main_merge", "true"),
        ("allow_production_deploy", "true"),
        ("allow_main_merge", '"true"'),
        ("allow_production_deploy", "1"),
        ("deploy_mode", '"workflow"'),
        ("deploy_command", '"make deploy"'),
        ("deploy_workflow", '"deploy.yml"'),
    ],
)
def test_should_refuse_with_cf608_saying_post_mvp_when_a_post_mvp_key_is_set(node_config, key, toml_value):
    # Arrange
    _set_key(node_config, key, toml_value)

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message.startswith(f"factory.toml: {key} is post-MVP")


def test_should_refuse_with_cf608_naming_file_and_key_when_a_value_has_the_wrong_type(node_config):
    # Arrange
    _set_key(node_config, "max_labs", '"five"')

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message == "factory.toml: max_labs: 'five' is not of type 'integer'"


def test_should_refuse_with_cf608_naming_the_key_when_a_key_is_unknown(node_config):
    # Arrange
    _set_key(node_config, "budget", "5")

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message.startswith("factory.toml: ")
    assert "'budget'" in error.message


def test_should_refuse_with_cf608_naming_the_file_when_a_profile_is_missing(node_config):
    # Arrange
    (node_config / "profiles" / "dev.toml").unlink()

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message == "profiles/dev.toml is missing"


def test_should_refuse_with_cf608_naming_file_and_key_when_a_profile_breaks_its_schema(node_config):
    # Arrange
    profile = node_config / "profiles" / "dev.toml"
    profile.write_text(profile.read_text(encoding="utf-8").replace('effort = "high"', 'effort = "extreme"'))

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message.startswith("profiles/dev.toml: effort: ")


def test_should_refuse_with_cf608_naming_the_file_when_the_active_term_set_is_missing(node_config):
    # Arrange
    _set_key(node_config, "active_term_set", '"galaxy"')

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message == "term-sets/galaxy.toml is missing"


@pytest.mark.parametrize("active_term_set", ["../profiles/po", "Teyvat", "tey vat"])
def test_should_refuse_with_cf608_naming_the_key_when_the_active_term_set_is_not_a_plain_name(
    node_config, active_term_set
):
    # Arrange
    _set_key(node_config, "active_term_set", json.dumps(active_term_set))

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message.startswith("factory.toml: active_term_set: ")


def test_should_refuse_with_cf608_naming_the_file_when_the_term_set_name_differs_from_its_file(node_config):
    # Arrange
    shutil.copy(node_config / "term-sets" / "teyvat.toml", node_config / "term-sets" / "galaxy.toml")
    _set_key(node_config, "active_term_set", '"galaxy"')

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message == "term-sets/galaxy.toml: name: 'teyvat' differs from active_term_set 'galaxy'"


def test_should_refuse_with_cf608_naming_file_and_key_when_a_quality_check_breaks_its_schema(node_config):
    # Arrange
    quality = node_config / "quality.toml"
    quality.write_text(quality.read_text(encoding="utf-8").replace('rule = "min"', 'rule = "most"'))

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message.startswith("quality.toml: checks.coverage-changed-lines.rule: ")


def test_should_refuse_with_cf608_naming_the_file_when_a_file_is_not_valid_toml(node_config):
    # Arrange
    (node_config / "profiles" / "po.toml").write_text("model = \n", encoding="utf-8")

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message.startswith("profiles/po.toml is not valid TOML")


def test_should_refuse_with_cf608_naming_the_file_when_a_file_is_not_utf8(node_config):
    # Arrange
    (node_config / "profiles" / "po.toml").write_bytes(b'model = "\xff"\n')

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message.startswith("profiles/po.toml cannot be read: ")


def test_should_refuse_with_cf608_naming_the_file_when_a_file_is_a_directory(node_config):
    # Arrange
    (node_config / "quality.toml").unlink()
    (node_config / "quality.toml").mkdir()

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message.startswith("quality.toml cannot be read: ")


def test_should_use_the_active_term_set_when_enterprise_is_chosen(node_config):
    # Arrange
    _set_key(node_config, "active_term_set", '"enterprise"')

    # Act
    config = load_config(node_config, JsonschemaValidator())

    # Assert
    assert config.term_set.display_name("po") == "Product Owner"
    assert config.term_set.display_name("lab-1-dev") == "Squad 1 Dev Agent"
