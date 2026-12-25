import json
import re
import tomllib
from collections.abc import Mapping
from pathlib import Path
from types import MappingProxyType
from typing import Any

from celestia.shared.domain.apis.schema_validator import SchemaValidator
from celestia.shared.domain.entities.config import (
    Config,
    FactorySettings,
    Profile,
    QualityCheck,
    TermSet,
    TimeoutSettings,
    name_of,
    pronouns_are_valid,
)
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.claude_provider import canonical_model
from celestia.shared.domain.rules.lab_slot import lab_name_key
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.domain.types.product_layout import ProductLayout
from celestia.utils.error_codes import ErrorCode

SCHEMAS = Path(__file__).resolve().parent / "schemas"
# Where a runtime tree keeps the schemas of the `config/` folder beside it.
SCHEMAS_IN_TREE = Path("celestia", "shared", "config", "schemas")
FACTORY_FILE = "factory.toml"
QUALITY_FILE = "quality.toml"
# Empty means missing or "", whatever the schema type, so these are checked before the schema (CF604).
REQUIRED_USER_KEYS = (
    "budget_usd_per_day",
    "user_priorities_path",
    "user_github_login",
    "github_app_id",
    "github_installation_id",
    "board_project_number",
)
POST_MVP_SWITCHES = ("allow_main_merge", "allow_production_deploy")
POST_MVP_DEPLOY_KEYS = ("deploy_mode", "deploy_command", "deploy_workflow")
# The Term Set name becomes a file name, so it may not hold a path separator or "..".
TERM_SET_NAME = re.compile(r"[a-z0-9-]+")


class ConfigError(Exception):
    def __init__(self, error_code: ErrorCode, message: str) -> None:
        super().__init__(message)
        self.error_code = error_code
        self.message = message


def load_config(config_directory: Path, validator: SchemaValidator) -> Config:
    """Load and check every file in .factory-runtime/config/; raise ConfigError on the first problem."""
    factory = _read_toml(config_directory, FACTORY_FILE)
    _check_required_keys_filled(factory)
    _check_post_mvp_switches_off(factory)
    factory = _validate(validator, factory, "factory-config", config_directory, FACTORY_FILE)
    settings = _factory_settings(factory)
    profiles = {role: _load_profile(config_directory, validator, role) for role in Role}
    _check_review_lead_model(profiles)
    term_set = _load_term_set(config_directory, validator, settings.active_term_set)
    quality = _read_toml(config_directory, QUALITY_FILE)
    quality = _validate(validator, quality, "quality", config_directory, QUALITY_FILE)
    return Config(
        factory=settings,
        profiles=MappingProxyType(profiles),
        term_set=term_set,
        quality_checks=tuple(
            QualityCheck(
                name=name,
                command=_stack_setting(check["command"]),
                rule=check["rule"],
                threshold=check.get("threshold"),
            )
            for name, check in quality["checks"].items()
        ),
    )


def _read_toml(config_directory: Path, relative_path: str) -> dict[str, Any]:
    path = config_directory / relative_path
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        raise ConfigError(ErrorCode.CONFIG_INVALID, f"{relative_path} is missing") from None
    except (UnicodeDecodeError, OSError) as error:
        raise ConfigError(ErrorCode.CONFIG_INVALID, f"{relative_path} cannot be read: {error}") from None
    try:
        return tomllib.loads(text)
    except tomllib.TOMLDecodeError as error:
        raise ConfigError(ErrorCode.CONFIG_INVALID, f"{relative_path} is not valid TOML: {error}") from None


def _check_required_keys_filled(factory: dict[str, Any]) -> None:
    empty = [
        key
        for key in REQUIRED_USER_KEYS
        if isinstance(value := factory.get(key, ""), str) and not value.strip()
    ]
    if empty:
        raise ConfigError(
            ErrorCode.CONFIG_MISSING,
            f"{FACTORY_FILE}: required settings are empty: {', '.join(empty)}",
        )


def _check_post_mvp_switches_off(factory: dict[str, Any]) -> None:
    for key in POST_MVP_SWITCHES:
        if key in factory and factory[key] is not False:
            raise ConfigError(
                ErrorCode.CONFIG_INVALID,
                f"{FACTORY_FILE}: {key} is post-MVP; the MVP needs false",
            )
    for key in POST_MVP_DEPLOY_KEYS:
        if key in factory:
            raise ConfigError(
                ErrorCode.CONFIG_INVALID,
                f"{FACTORY_FILE}: {key} is post-MVP; the MVP needs it removed",
            )


def _validate(
    validator: SchemaValidator,
    document: dict[str, Any],
    schema_name: str,
    config_directory: Path,
    relative_path: str,
) -> dict[str, Any]:
    """The document as this version knows it, once two schemas accept it.

    The running version also reads the config of the next one: before the install, and at each launch until
    it ends. So the schema of the tree that holds the config checks the whole document. A setting that only
    that tree knows is then left out, and this version's schema still checks every setting it knows.
    """
    own = _read_schema(SCHEMAS / f"{schema_name}.schema.json", relative_path)
    beside = config_directory.parent / SCHEMAS_IN_TREE / f"{schema_name}.schema.json"
    if beside.is_file():
        try:
            _refuse_violation(validator, document, _read_schema(beside, relative_path), relative_path)
        except ConfigError:
            raise
        except Exception as error:  # noqa: BLE001 -- a wrong schema of another tree must refuse only that tree
            raise ConfigError(
                ErrorCode.CONFIG_INVALID, f"{relative_path}: its schema is not correct: {error!r}"
            ) from None
    known = _known_settings(document, own)
    _refuse_violation(validator, known, own, relative_path)
    return known


def _read_schema(path: Path, relative_path: str) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise ConfigError(
            ErrorCode.CONFIG_INVALID, f"{relative_path}: its schema cannot be read: {error}"
        ) from None


def _refuse_violation(
    validator: SchemaValidator, document: dict[str, Any], schema: dict[str, Any], relative_path: str
) -> None:
    violation = validator.first_violation(document, schema)
    if violation is None:
        return
    location = ".".join(str(part) for part in violation.path)
    where = f"{relative_path}: {location}" if location else relative_path
    raise ConfigError(ErrorCode.CONFIG_INVALID, f"{where}: {violation.reason}")


def _known_settings(document: dict[str, Any], schema: Mapping[str, Any]) -> dict[str, Any]:
    """`document` without the keys a closed object of `schema` does not name, at every depth."""
    properties = schema.get("properties", {})
    others = schema.get("additionalProperties", True)
    known = {}
    for key, value in document.items():
        if key not in properties and others is False:
            continue
        inner = properties.get(key, others)
        known[key] = (
            _known_settings(value, inner) if isinstance(value, dict) and isinstance(inner, dict) else value
        )
    return known


def _load_profile(config_directory: Path, validator: SchemaValidator, role: Role) -> Profile:
    relative_path = f"profiles/{role}.toml"
    profile = _read_toml(config_directory, relative_path)
    profile = _validate(validator, profile, "profile", config_directory, relative_path)
    return Profile(**profile)


def _check_review_lead_model(profiles: Mapping[Role, Profile]) -> None:
    """FR-9, AD-21: a Review Lead on the Dev Agent's model is a second pair of the same eyes.

    The two file values are read through `canonical_model`, the same normalisation the launch path uses,
    so `sonnet`, `claude-sonnet-5-5` and a case or spacing variant all name the Dev Agent's model.
    """
    review_lead, dev = profiles[Role.REVIEW_LEAD].model, profiles[Role.DEV].model
    if canonical_model(review_lead) == canonical_model(dev):
        raise ConfigError(
            ErrorCode.CONFIG_INVALID,
            f"profiles/{Role.REVIEW_LEAD}.toml: model: {review_lead!r} is the Dev Agent's model; the "
            "Review Lead needs a stronger one",
        )


def _load_term_set(config_directory: Path, validator: SchemaValidator, active_term_set: str) -> TermSet:
    if not TERM_SET_NAME.fullmatch(active_term_set):
        raise ConfigError(
            ErrorCode.CONFIG_INVALID,
            f"{FACTORY_FILE}: active_term_set: {active_term_set!r} may use only a-z, 0-9 and -",
        )
    relative_path = f"term-sets/{active_term_set}.toml"
    term_set = _read_toml(config_directory, relative_path)
    term_set = _validate(validator, term_set, "term-set", config_directory, relative_path)
    if term_set["name"] != active_term_set:
        raise ConfigError(
            ErrorCode.CONFIG_INVALID,
            f"{relative_path}: name: {term_set['name']!r} differs from active_term_set {active_term_set!r}",
        )
    names = dict(term_set["names"])
    seen: dict[str, str] = {}
    for fixed_id, value in names.items():
        raw_name = value if isinstance(value, str) else None
        if isinstance(value, Mapping):
            raw_name = value.get("name")
        if not isinstance(raw_name, str):
            raise ConfigError(
                ErrorCode.CONFIG_INVALID,
                f"{relative_path}: names.{fixed_id}: the display name must be a string",
            )
        name = name_of(value)
        if not lab_name_key(name):
            raise ConfigError(
                ErrorCode.CONFIG_INVALID,
                f"{relative_path}: names.{fixed_id}: the display name must not be blank",
            )
        if "(" in name or ")" in name:
            raise ConfigError(
                ErrorCode.CONFIG_INVALID,
                f"{relative_path}: names.{fixed_id}: the display name may not hold parentheses",
            )
        key = lab_name_key(name)
        if key in seen:
            raise ConfigError(
                ErrorCode.CONFIG_INVALID,
                f"{relative_path}: names.{fixed_id}: the display name repeats names.{seen[key]}",
            )
        seen[key] = fixed_id
        if isinstance(value, Mapping):
            normalized = dict(value)
            normalized["name"] = name
            if "pronouns" in normalized:
                pronouns = normalized["pronouns"]
                if not isinstance(pronouns, str):
                    raise ConfigError(
                        ErrorCode.CONFIG_INVALID,
                        f"{relative_path}: names.{fixed_id}.pronouns: the pronouns must be a string",
                    )
                if not pronouns.strip():
                    raise ConfigError(
                        ErrorCode.CONFIG_INVALID,
                        f"{relative_path}: names.{fixed_id}.pronouns: the pronouns must not be blank",
                    )
                if not pronouns_are_valid(pronouns):
                    raise ConfigError(
                        ErrorCode.CONFIG_INVALID,
                        f"{relative_path}: names.{fixed_id}.pronouns: the pronouns must be 1 to 40 "
                        "characters",
                    )
                normalized["pronouns"] = pronouns.strip()
            names[fixed_id] = normalized
        else:
            names[fixed_id] = name
    return TermSet(
        name=term_set["name"],
        lab_naming_prompt=term_set["lab_naming_prompt"],
        names=MappingProxyType(names),
    )


def _stack_setting(value: str) -> str | None:
    """A stack setting that is blank is not set (D28)."""
    return value.strip() or None


def _factory_settings(factory: dict[str, Any]) -> FactorySettings:
    # The post-MVP check leaves the switches only as false, so Config does not keep them.
    settings = {key: value for key, value in factory.items() if key not in POST_MVP_SWITCHES}
    for key in ("always_review", "app_env_keys"):
        if key in settings:
            settings[key] = tuple(settings[key])
    settings["app_start_command"] = _stack_setting(settings.get("app_start_command", ""))
    settings["test_command"] = _stack_setting(settings.get("test_command", ""))
    settings["board_owner"] = _stack_setting(settings.get("board_owner", ""))
    settings["timeouts"] = TimeoutSettings(**settings.get("timeouts", {}))
    if "main_branch" in settings:
        settings["main_branch"] = _main_branch(settings["main_branch"])
    if "layout" in settings:
        settings["layout"] = product_layout(settings["layout"])
    return FactorySettings(**settings)


def product_layout(document: Any) -> ProductLayout:
    """`[layout]` as the one `ProductLayout`; `CF608` names the key of a wrong value."""
    try:
        return ProductLayout.from_document(document)
    except (ValueError, TypeError) as error:
        raise ConfigError(ErrorCode.CONFIG_INVALID, f"{FACTORY_FILE}: {error}") from None


def _main_branch(name: str) -> MainBranch:
    try:
        return MainBranch(name)
    except ValueError as error:
        raise ConfigError(ErrorCode.CONFIG_INVALID, f"{FACTORY_FILE}: main_branch: {error}") from None
