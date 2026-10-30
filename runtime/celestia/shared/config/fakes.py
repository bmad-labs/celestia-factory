"""Test helpers: lay out a config folder as the installer does."""

import json
import re
import shutil
from pathlib import Path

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


def set_key(config_directory: Path, key: str, toml_value: str | None) -> None:
    """Replace the line of key in factory.toml, add it when absent, or remove it when toml_value is None."""
    path = config_directory / "factory.toml"
    text = path.read_text(encoding="utf-8")
    line = "" if toml_value is None else f"{key} = {toml_value}\n"
    text, count = re.subn(rf"^{re.escape(key)} = .*\n", line, text, flags=re.MULTILINE)
    if count == 0:
        text += line
    path.write_text(text, encoding="utf-8")


def install_config(config_directory: Path, stack: str) -> Path:
    """Lay out config as the installer does for stack, with the 6 User keys filled."""
    shutil.copytree(
        INSTALLED_DEFAULTS, config_directory, ignore=shutil.ignore_patterns("*.py", "__pycache__")
    )
    shutil.copy(PRESETS / stack / "quality.toml", config_directory / "quality.toml")
    app_start_command = json.dumps(STACKS[stack]["app_start_command"])
    for key, value in {**USER_KEYS, "app_start_command": app_start_command}.items():
        set_key(config_directory, key, value)
    return config_directory
