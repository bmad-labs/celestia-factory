"""Test helpers: lay out a config folder as the installer does."""

import json
import shutil
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[4]
INSTALLED_DEFAULTS = REPO_ROOT / "runtime" / "config"
PRESETS = REPO_ROOT / "installer" / "presets"
SCHEMAS_IN_TREE = Path("celestia", "shared", "config", "schemas")
STACKS = json.loads((PRESETS / "stacks.json").read_text(encoding="utf-8"))
USER_KEYS = {
    "budget_usd_per_day": "25",
    "user_priorities_path": '"docs/priorities.md"',
    "user_github_login": '"octocat"',
    "github_app_id": "123456",
    "github_installation_id": "7890",
    "board_project_number": "3",
}


def set_key(config_directory: Path, key: str, toml_value: str | None) -> None:
    """Replace the top-level line of key in factory.toml, add it when absent, or remove it when toml_value
    is None. A new key goes above the first table, where TOML keeps top-level keys."""
    path = config_directory / "factory.toml"
    lines = path.read_text(encoding="utf-8").splitlines(keepends=True)
    first_table = next((index for index, text in enumerate(lines) if text.startswith("[")), len(lines))
    top, tables = lines[:first_table], lines[first_table:]
    line = [] if toml_value is None else [f"{key} = {toml_value}\n"]
    found = next((index for index, text in enumerate(top) if text.startswith(f"{key} = ")), None)
    if found is not None:
        top[found : found + 1] = line
    else:
        if top and not top[-1].endswith("\n"):
            top[-1] += "\n"
        top += line
    text = "".join(top + tables)
    path.write_text(text, encoding="utf-8")


def install_config(config_directory: Path, stack: str) -> Path:
    """Lay out config as the installer does for stack: the 6 User keys filled, the schemas in the same tree."""
    shutil.copytree(
        INSTALLED_DEFAULTS, config_directory, ignore=shutil.ignore_patterns("*.py", "__pycache__")
    )
    schemas = config_directory.parent / SCHEMAS_IN_TREE
    if not schemas.exists():
        shutil.copytree(REPO_ROOT / "runtime" / SCHEMAS_IN_TREE, schemas)
    shutil.copy(PRESETS / stack / "quality.toml", config_directory / "quality.toml")
    stack_settings = {key: json.dumps(STACKS[stack][key]) for key in ("app_start_command", "test_command")}
    for key, value in {**USER_KEYS, **stack_settings}.items():
        set_key(config_directory, key, value)
    return config_directory
