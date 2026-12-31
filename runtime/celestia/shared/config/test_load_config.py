import dataclasses
import json
import re
import shutil
import tomllib
from pathlib import Path

import pytest

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.config.fakes import (
    INSTALLED_DEFAULTS,
    SCHEMAS_IN_TREE,
    STACKS,
    install_config,
    set_key,
)
from celestia.shared.config.load_config import ConfigError, load_config
from celestia.shared.domain.entities.config import pronouns_of
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.domain.types.product_layout import ProductLayout
from celestia.utils.error_codes import ErrorCode

OPTIONAL_KEYS = [
    "max_labs",
    "active_term_set",
    "always_review",
    "app_start_command",
    "test_command",
    "app_env_keys",
    "factory_wiki_path",
    "main_branch",
    "open_iterm_on_start",
    "warn_on_battery",
    "allow_main_merge",
    "allow_production_deploy",
]


@pytest.fixture
def node_config(tmp_path) -> Path:
    return install_config(tmp_path / "config", "node")


def _load_error(config_directory: Path) -> ConfigError:
    with pytest.raises(ConfigError) as caught:
        load_config(config_directory, JsonschemaValidator())
    return caught.value


def _write_model(config_directory: Path, role: str, model: str) -> None:
    profile = config_directory / "profiles" / f"{role}.toml"
    profile.write_text(
        re.sub(
            r"^model = .*$",
            f'model = "{model}"',
            profile.read_text(encoding="utf-8"),
            count=1,
            flags=re.MULTILINE,
        ),
        encoding="utf-8",
    )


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
    assert config.profiles[Role.REVIEW_LEAD].model != config.profiles[Role.DEV].model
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


def test_should_refuse_with_cf608_naming_the_file_and_key_when_the_review_lead_shares_the_dev_model(
    node_config,
):
    # Arrange
    dev = tomllib.loads((node_config / "profiles" / "dev.toml").read_text(encoding="utf-8"))["model"]
    review_lead = node_config / "profiles" / "review-lead.toml"
    review_lead.write_text(
        re.sub(
            r"^model = .*$",
            f'model = "{dev}"',
            review_lead.read_text(encoding="utf-8"),
            count=1,
            flags=re.MULTILINE,
        ),
        encoding="utf-8",
    )

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert "profiles/review-lead.toml: model" in error.message
    assert dev in error.message


@pytest.mark.parametrize(
    ("dev_model", "review_lead_model"),
    [
        ("sonnet", "claude-sonnet-5-5"),
        ("claude-sonnet-5-5", "  Claude-Sonnet-5-5  "),
    ],
    ids=["family-against-id", "case-and-spaces"],
)
def test_should_refuse_cf608_when_the_two_models_name_the_same_family(
    node_config, dev_model, review_lead_model
):
    # Arrange
    _write_model(node_config, "dev", dev_model)
    _write_model(node_config, "review-lead", review_lead_model)

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert "profiles/review-lead.toml: model" in error.message


def test_should_load_when_the_two_models_name_different_families(node_config):
    # Arrange
    _write_model(node_config, "dev", "sonnet")
    _write_model(node_config, "review-lead", "claude-opus-5-5")

    # Act
    config = load_config(node_config, JsonschemaValidator())

    # Assert
    assert config.profiles[Role.REVIEW_LEAD].model == "claude-opus-5-5"
    assert config.profiles[Role.DEV].model == "sonnet"


@pytest.mark.parametrize("stack", list(STACKS))
def test_should_load_with_the_preset_stack_settings_when_a_stack_is_installed(tmp_path, stack):
    # Arrange
    config_directory = install_config(tmp_path / "config", stack)
    expected_app_start_command = STACKS[stack]["app_start_command"] or None
    expected_test_command = STACKS[stack]["test_command"] or None

    # Act
    config = load_config(config_directory, JsonschemaValidator())

    # Assert
    assert config.factory.app_start_command == expected_app_start_command
    assert config.factory.test_command == expected_test_command
    assert len(config.quality_checks) == 5
    assert all((check.command is None) == (stack == "other") for check in config.quality_checks)


def test_should_use_the_configuration_defaults_when_optional_keys_are_absent(node_config):
    # Arrange
    for key in OPTIONAL_KEYS:
        set_key(node_config, key, None)

    # Act
    config = load_config(node_config, JsonschemaValidator())

    # Assert
    assert config.factory.max_labs == 5
    assert config.factory.active_term_set == "teyvat"
    assert config.factory.open_iterm_on_start is True
    assert config.factory.warn_on_battery is True
    assert config.factory.factory_wiki_path == "docs/wiki/"
    assert config.factory.always_review == ()
    assert config.factory.app_env_keys == ()
    assert config.factory.app_start_command is None
    assert config.factory.test_command is None


def test_should_mark_stack_settings_not_set_when_they_hold_only_spaces(node_config):
    # Arrange
    set_key(node_config, "app_start_command", '"   "')
    set_key(node_config, "test_command", '"   "')
    quality = node_config / "quality.toml"
    quality.write_text(quality.read_text(encoding="utf-8").replace('"npm run lint"', '" "'))

    # Act
    config = load_config(node_config, JsonschemaValidator())

    # Assert
    assert config.factory.app_start_command is None
    assert config.factory.test_command is None
    assert config.quality_checks[0].command is None


def test_should_refuse_with_cf604_naming_the_key_when_a_required_key_is_empty(node_config):
    # Arrange
    set_key(node_config, "github_app_id", '""')

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_MISSING
    assert "github_app_id" in error.message


def test_should_refuse_with_cf604_naming_the_key_when_a_required_key_holds_only_spaces(node_config):
    # Arrange
    set_key(node_config, "user_github_login", '" "')

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_MISSING
    assert "user_github_login" in error.message


def test_should_refuse_with_cf604_naming_the_key_when_a_required_key_is_missing(node_config):
    # Arrange
    set_key(node_config, "user_github_login", None)

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_MISSING
    assert "user_github_login" in error.message


def test_should_leave_board_owner_unset_when_the_key_is_absent(node_config):
    # Arrange
    set_key(node_config, "board_owner", None)

    # Act
    config = load_config(node_config, JsonschemaValidator())

    # Assert
    assert config.factory.board_owner is None


def test_should_load_board_owner_when_the_key_names_an_org(node_config):
    # Arrange
    set_key(node_config, "board_owner", '"bmad-labs"')

    # Act
    config = load_config(node_config, JsonschemaValidator())

    # Assert
    assert config.factory.board_owner == "bmad-labs"


def test_should_name_main_when_the_main_branch_key_is_absent(node_config):
    # Arrange
    set_key(node_config, "main_branch", None)

    # Act
    config = load_config(node_config, JsonschemaValidator())

    # Assert
    assert config.factory.main_branch == MainBranch("main")


def test_should_load_the_main_branch_when_the_key_names_another_branch(node_config):
    # Arrange
    set_key(node_config, "main_branch", '"idea/x"')

    # Act
    config = load_config(node_config, JsonschemaValidator())

    # Assert
    assert config.factory.main_branch.remote == "origin/idea/x"


@pytest.mark.parametrize("name", ["staging", "factory/state", "plan/a", "", "-x", "a..b"])
def test_should_refuse_cf608_naming_the_key_when_main_branch_is_not_a_product_branch(node_config, name):
    # Arrange
    set_key(node_config, "main_branch", json.dumps(name))

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message.startswith("factory.toml: main_branch: ")


def test_should_refuse_cf608_naming_the_key_when_main_branch_is_not_a_string(node_config):
    # Arrange
    set_key(node_config, "main_branch", "5")

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert "main_branch" in error.message


def test_should_let_the_factory_approve_gold_and_the_user_the_rest_when_no_key_is_set(node_config):
    # Arrange
    for key in ("gold_approver", "silver_approver", "bronze_approver"):
        set_key(node_config, key, None)

    # Act
    factory = load_config(node_config, JsonschemaValidator()).factory

    # Assert
    approvers = (factory.gold_approver, factory.silver_approver, factory.bronze_approver)
    assert approvers == ("factory", "user", "user")


@pytest.mark.parametrize("key", ["gold_approver", "silver_approver", "bronze_approver"])
def test_should_refuse_cf608_naming_the_key_when_an_approver_is_unknown(node_config, key):
    # Arrange
    set_key(node_config, key, '"nobody"')

    # Act
    act = lambda: load_config(node_config, JsonschemaValidator())

    # Assert
    with pytest.raises(ConfigError, match=key) as raised:
        act()
    assert raised.value.error_code is ErrorCode.CONFIG_INVALID


def test_should_let_the_factory_approve_bronze_when_the_key_says_so(node_config):
    # Arrange
    set_key(node_config, "bronze_approver", '"factory"')

    # Act
    factory = load_config(node_config, JsonschemaValidator()).factory

    # Assert
    assert factory.bronze_approver == "factory"


@pytest.mark.parametrize(("value", "merges"), [(None, True), ("false", False)], ids=["no key", "false"])
def test_should_let_the_director_merge_unless_the_switch_says_false(node_config, value, merges):
    # Arrange
    set_key(node_config, "director_merges_proposals", value)

    # Act
    factory = load_config(node_config, JsonschemaValidator()).factory

    # Assert
    assert factory.director_merges_proposals is merges


def test_should_load_board_project_number_zero_when_no_board_is_set(node_config):
    # Arrange
    set_key(node_config, "board_project_number", "0")

    # Act
    config = load_config(node_config, JsonschemaValidator())

    # Assert
    assert config.factory.board_project_number == 0


def test_should_check_empty_keys_before_the_schema_when_a_key_is_empty_and_another_has_a_wrong_type(
    node_config,
):
    # Arrange
    set_key(node_config, "board_project_number", '""')
    set_key(node_config, "max_labs", '"five"')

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
    set_key(node_config, key, toml_value)

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message.startswith(f"factory.toml: {key} is post-MVP")


def test_should_refuse_with_cf608_naming_file_and_key_when_a_value_has_the_wrong_type(node_config):
    # Arrange
    set_key(node_config, "max_labs", '"five"')

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message == "factory.toml: max_labs: 'five' is not of type 'integer'"


def test_should_refuse_with_cf608_naming_the_key_when_a_key_is_unknown(node_config):
    # Arrange
    set_key(node_config, "budget", "5")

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
    set_key(node_config, "active_term_set", '"galaxy"')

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
    set_key(node_config, "active_term_set", json.dumps(active_term_set))

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message.startswith("factory.toml: active_term_set: ")


def test_should_refuse_with_cf608_naming_the_file_when_the_term_set_name_differs_from_its_file(node_config):
    # Arrange
    shutil.copy(node_config / "term-sets" / "teyvat.toml", node_config / "term-sets" / "galaxy.toml")
    set_key(node_config, "active_term_set", '"galaxy"')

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
    set_key(node_config, "active_term_set", '"enterprise"')

    # Act
    config = load_config(node_config, JsonschemaValidator())

    # Assert
    assert config.term_set.display_name("po") == "Product Owner"
    assert config.term_set.display_name("lab-1-dev") == "Squad 1 Dev Agent"


def _names_without_pronouns(term_set) -> list[str]:
    """The entries whose stored value carries no pronoun, not those that fall back to `they/them`."""
    return [
        fixed_id
        for fixed_id, value in term_set.names.items()
        if not (isinstance(value, dict) and isinstance(value.get("pronouns"), str) and value["pronouns"])
    ]


def _shipped_term_sets() -> list[str]:
    return sorted(path.stem for path in (INSTALLED_DEFAULTS / "term-sets").glob("*.toml"))


def test_should_carry_pronouns_for_every_shipped_name_when_the_term_sets_load(tmp_path):
    # Arrange
    loaded = {}
    for term_set_name in _shipped_term_sets():
        directory = install_config(tmp_path / term_set_name, "node")
        set_key(directory, "active_term_set", f'"{term_set_name}"')
        loaded[term_set_name] = load_config(directory, JsonschemaValidator())

    # Act
    missing = {name: _names_without_pronouns(config.term_set) for name, config in loaded.items()}

    # Assert
    assert missing == {key: [] for key in _shipped_term_sets()}


def test_should_name_the_entry_without_pronouns_when_a_term_set_holds_a_bare_name(node_config):
    # Arrange
    path = node_config / "term-sets" / "teyvat.toml"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            'po = { name = "Nahida", pronouns = "she/her" }', 'po = "Nahida"'
        ),
        encoding="utf-8",
    )

    # Act
    config = load_config(node_config, JsonschemaValidator())
    missing = _names_without_pronouns(config.term_set)

    # Assert
    assert missing == ["po"]


class AcceptingValidator:
    """Answers no violation, so a test reaches the loader's own checks."""

    def first_violation(self, document, schema):
        return None


def test_should_read_the_name_when_a_term_set_entry_is_an_object(node_config):
    # Arrange
    validator = JsonschemaValidator()

    # Act
    config = load_config(node_config, validator)

    # Assert
    assert config.term_set.display_name("po") == "Nahida"
    assert config.term_set.display_names["po"] == "Nahida"
    assert pronouns_of(config.term_set.names["po"]) == "she/her"


def test_should_strip_a_padded_pronoun_when_a_term_set_entry_holds_one(node_config):
    # Arrange
    path = node_config / "term-sets" / "teyvat.toml"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            'po = { name = "Nahida", pronouns = "she/her" }',
            'po = { name = "Nahida", pronouns = "  she/her  " }',
        ),
        encoding="utf-8",
    )

    # Act
    config = load_config(node_config, JsonschemaValidator())

    # Assert
    assert pronouns_of(config.term_set.names["po"]) == "she/her"


def test_should_read_the_name_when_a_term_set_entry_is_a_bare_string(node_config):
    # Arrange
    path = node_config / "term-sets" / "teyvat.toml"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            'po = { name = "Nahida", pronouns = "she/her" }', 'po = "Nahida"'
        ),
        encoding="utf-8",
    )

    # Act
    config = load_config(node_config, JsonschemaValidator())

    # Assert
    assert config.term_set.display_name("po") == "Nahida"
    assert pronouns_of(config.term_set.names["po"]) == "they/them"


def test_should_refuse_cf608_when_a_term_set_entry_has_no_string_name(node_config):
    # Arrange
    path = node_config / "term-sets" / "teyvat.toml"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            'po = { name = "Nahida", pronouns = "she/her" }', "po = { name = 5 }"
        ),
        encoding="utf-8",
    )

    # Act
    with pytest.raises(ConfigError) as caught:
        load_config(node_config, AcceptingValidator())

    # Assert
    error = caught.value
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message == "term-sets/teyvat.toml: names.po: the display name must be a string"


def test_should_refuse_cf608_when_a_term_set_entry_has_pronouns_that_are_not_a_string(node_config):
    # Arrange
    path = node_config / "term-sets" / "teyvat.toml"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            'po = { name = "Nahida", pronouns = "she/her" }',
            'po = { name = "Nahida", pronouns = 5 }',
        ),
        encoding="utf-8",
    )

    # Act
    with pytest.raises(ConfigError) as caught:
        load_config(node_config, AcceptingValidator())

    # Assert
    error = caught.value
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message == "term-sets/teyvat.toml: names.po.pronouns: the pronouns must be a string"


@pytest.mark.parametrize("blank", ["", "   "])
def test_should_refuse_cf608_when_a_term_set_entry_has_blank_pronouns(node_config, blank):
    # Arrange
    path = node_config / "term-sets" / "teyvat.toml"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            'po = { name = "Nahida", pronouns = "she/her" }',
            f'po = {{ name = "Nahida", pronouns = "{blank}" }}',
        ),
        encoding="utf-8",
    )

    # Act
    with pytest.raises(ConfigError) as caught:
        load_config(node_config, AcceptingValidator())

    # Assert
    error = caught.value
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message == "term-sets/teyvat.toml: names.po.pronouns: the pronouns must not be blank"


def test_should_accept_a_pronoun_the_schema_allows_when_it_is_not_a_pair(node_config):
    # Arrange
    path = node_config / "term-sets" / "teyvat.toml"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            'po = { name = "Nahida", pronouns = "she/her" }',
            'po = { name = "Nahida", pronouns = "she/her (preferred)" }',
        ),
        encoding="utf-8",
    )

    # Act
    config = load_config(node_config, JsonschemaValidator())

    # Assert
    assert pronouns_of(config.term_set.names["po"]) == "she/her (preferred)"


def test_should_refuse_cf608_when_a_term_set_entry_has_pronouns_longer_than_forty_characters(node_config):
    # Arrange
    path = node_config / "term-sets" / "teyvat.toml"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            'po = { name = "Nahida", pronouns = "she/her" }',
            f'po = {{ name = "Nahida", pronouns = "{"a" * 41}" }}',
        ),
        encoding="utf-8",
    )

    # Act
    with pytest.raises(ConfigError) as caught:
        load_config(node_config, AcceptingValidator())

    # Assert
    error = caught.value
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message == (
        "term-sets/teyvat.toml: names.po.pronouns: the pronouns must be 1 to 40 characters"
    )


def test_should_refuse_cf608_when_a_term_set_display_name_holds_the_prose_form(node_config):
    # Arrange
    path = node_config / "term-sets" / "teyvat.toml"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            'po = { name = "Nahida", pronouns = "she/her" }',
            'po = { name = "Product Owner (they/them)", pronouns = "they/them" }',
        ),
        encoding="utf-8",
    )

    # Act
    with pytest.raises(ConfigError) as caught:
        load_config(node_config, AcceptingValidator())

    # Assert
    error = caught.value
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message == "term-sets/teyvat.toml: names.po: the display name may not hold parentheses"


def test_should_refuse_cf608_when_a_term_set_display_name_is_only_zero_width(node_config):
    # Arrange
    path = node_config / "term-sets" / "teyvat.toml"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            'po = { name = "Nahida", pronouns = "she/her" }',
            'po = { name = "\u200b", pronouns = "they/them" }',
        ),
        encoding="utf-8",
    )

    # Act
    with pytest.raises(ConfigError) as caught:
        load_config(node_config, AcceptingValidator())

    # Assert
    error = caught.value
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message == "term-sets/teyvat.toml: names.po: the display name must not be blank"


def test_should_trim_a_padded_display_name_when_a_term_set_loads(node_config):
    # Arrange
    path = node_config / "term-sets" / "teyvat.toml"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            'po = { name = "Nahida", pronouns = "she/her" }',
            'po = { name = "  Nahida  ", pronouns = "she/her" }',
        ),
        encoding="utf-8",
    )

    # Act
    config = load_config(node_config, JsonschemaValidator())

    # Assert
    assert config.term_set.display_names["po"] == "Nahida"
    assert config.term_set.names["po"]["name"] == "Nahida"


def test_should_refuse_cf608_when_a_term_set_entry_has_a_blank_display_name(node_config):
    # Arrange
    path = node_config / "term-sets" / "teyvat.toml"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            'po = { name = "Nahida", pronouns = "she/her" }',
            'po = { name = "   ", pronouns = "she/her" }',
        ),
        encoding="utf-8",
    )

    # Act
    with pytest.raises(ConfigError) as caught:
        load_config(node_config, AcceptingValidator())

    # Assert
    error = caught.value
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message == "term-sets/teyvat.toml: names.po: the display name must not be blank"


@pytest.mark.parametrize("duplicate", ["Nahida", "NAHIDA", "  Nahida  "])
def test_should_refuse_cf608_when_two_term_set_entries_share_a_display_name(node_config, duplicate):
    # Arrange
    path = node_config / "term-sets" / "teyvat.toml"
    path.write_text(
        path.read_text(encoding="utf-8").replace(
            'architect = { name = "Zhongli", pronouns = "he/him" }',
            f'architect = {{ name = "{duplicate}", pronouns = "he/him" }}',
        ),
        encoding="utf-8",
    )

    # Act
    with pytest.raises(ConfigError) as caught:
        load_config(node_config, AcceptingValidator())

    # Assert
    error = caught.value
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message == ("term-sets/teyvat.toml: names.architect: the display name repeats names.po")


def test_should_read_the_timeouts_table_when_factory_toml_holds_one(node_config):
    # Arrange
    with (node_config / "factory.toml").open("a", encoding="utf-8") as file:
        file.write(
            "\n[timeouts]\nbusy_no_progress_min = 7\nbuild_pr_wait_min = 21\nmetric_reading_stale_min = 9\n"
        )

    # Act
    config = load_config(node_config, JsonschemaValidator())

    # Assert
    timeouts = config.factory.timeouts
    assert (
        timeouts.busy_no_progress_min,
        timeouts.build_pr_wait_min,
        timeouts.metric_reading_stale_min,
    ) == (7, 21, 9)


def test_should_read_claim_wait_min_and_plan_wait_min_when_timeouts_set_them(node_config):
    # Arrange
    with (node_config / "factory.toml").open("a", encoding="utf-8") as file:
        file.write("\n[timeouts]\nclaim_wait_min = 12\nplan_wait_min = 18\n")

    # Act
    config = load_config(node_config, JsonschemaValidator())

    # Assert
    assert (config.factory.timeouts.claim_wait_min, config.factory.timeouts.plan_wait_min) == (12, 18)


def test_should_read_the_three_stuck_session_waits_when_timeouts_set_them(node_config):
    # Arrange
    with (node_config / "factory.toml").open("a", encoding="utf-8") as file:
        file.write(
            "\n[timeouts]\ndeaf_wake_min = 4\nblocked_session_restart_min = 5\nsession_restart_cap = 3\n"
        )

    # Act
    config = load_config(node_config, JsonschemaValidator())

    # Assert
    timeouts = config.factory.timeouts
    assert (
        timeouts.deaf_wake_min,
        timeouts.blocked_session_restart_min,
        timeouts.session_restart_cap,
    ) == (4, 5, 3)


def test_should_keep_rd_1_defaults_when_factory_toml_holds_no_timeouts_table(node_config):
    # Arrange
    text = (node_config / "factory.toml").read_text(encoding="utf-8")
    assert "[timeouts]" not in text

    # Act
    config = load_config(node_config, JsonschemaValidator())

    # Assert
    timeouts = config.factory.timeouts
    assert (
        timeouts.busy_no_progress_min,
        timeouts.build_pr_wait_min,
        timeouts.metric_reading_stale_min,
    ) == (5, 15, 5)


def _set_layout(config_directory: Path, tables: str) -> None:
    """Replace the shipped `[layout]` tables, which close `factory.toml`, with `tables`."""
    path = config_directory / "factory.toml"
    text = path.read_text(encoding="utf-8")
    path.write_text(text[: text.index("\n[layout]")] + "\n" + tables, encoding="utf-8")


def test_should_keep_todays_layout_when_factory_toml_holds_no_layout_table(node_config):
    # Arrange
    _set_layout(node_config, "")

    # Act
    config = load_config(node_config, JsonschemaValidator())

    # Assert
    assert config.factory.layout == ProductLayout()


def test_should_load_the_layout_when_factory_toml_moves_the_folders_and_a_part(node_config):
    # Arrange
    _set_layout(
        node_config,
        '[layout]\nplanning_artifacts = ".ai-artifacts/planning-artifacts"\n'
        '[layout.blueprint]\ndesign = ["docs/designs/**"]\n[layout.files]\nepics = "plan.md"\n',
    )

    # Act
    layout = load_config(node_config, JsonschemaValidator()).factory.layout

    # Assert
    assert (layout.holdouts_folder, layout.blueprint.design, layout.epics) == (
        ".ai-artifacts/planning-artifacts/holdouts",
        ("docs/designs/**",),
        ".ai-artifacts/planning-artifacts/plan.md",
    )


@pytest.mark.parametrize(
    ("tables", "key"),
    [
        ('[layout]\nspecs = "../x"\n', "layout.specs"),
        ('[layout]\nspecs = "/abs"\n', "layout.specs"),
        ('[layout]\nspecs = ".claude/x"\n', "layout.specs"),
        ('[layout]\nholdouts = "."\n', "layout.holdouts"),
        ('[layout.files]\nepics = "a/b.md"\n', "layout.files"),
        ('[layout.files]\nepic_retro = "retro.md"\n', "layout.files.epic_retro"),
        ("[layout]\nfoo = 1\n", "layout"),
    ],
)
def test_should_refuse_cf608_naming_the_key_when_a_layout_value_is_wrong(node_config, tables, key):
    # Arrange
    _set_layout(node_config, tables)

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert error.message.startswith(f"factory.toml: {key}")


def _schema_beside(config_directory: Path) -> Path:
    return config_directory.parent / SCHEMAS_IN_TREE / "factory-config.schema.json"


def test_should_leave_out_a_setting_when_only_the_tree_of_the_config_knows_it(node_config):
    # Arrange
    beside = _schema_beside(node_config)
    schema = json.loads(beside.read_text(encoding="utf-8"))
    schema["properties"]["a_later_setting"] = {"type": "integer"}
    beside.write_text(json.dumps(schema), encoding="utf-8")
    set_key(node_config, "a_later_setting", "5")

    # Act
    config = load_config(node_config, JsonschemaValidator())

    # Assert
    assert not hasattr(config.factory, "a_later_setting")


def test_should_refuse_a_wrong_value_when_the_tree_of_the_config_knows_the_setting(node_config):
    # Arrange
    beside = _schema_beside(node_config)
    schema = json.loads(beside.read_text(encoding="utf-8"))
    schema["properties"]["a_later_setting"] = {"type": "integer"}
    beside.write_text(json.dumps(schema), encoding="utf-8")
    set_key(node_config, "a_later_setting", '"five"')

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert "a_later_setting" in error.message


@pytest.mark.parametrize("text", ["{", '{"type": 5}'], ids=["not-json", "not-a-schema"])
def test_should_refuse_the_tree_when_its_schema_is_broken(node_config, text):
    # Arrange
    _schema_beside(node_config).write_text(text, encoding="utf-8")

    # Act
    error = _load_error(node_config)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_INVALID
    assert "its schema" in error.message
