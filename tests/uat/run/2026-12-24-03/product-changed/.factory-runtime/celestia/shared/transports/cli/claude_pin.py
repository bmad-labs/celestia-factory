"""The pinned Claude Code version, read without the schema load (AD-22).

The CLI and `install-check` need the pin before a Factory exists, and a broken `quality.toml` or Profile
must not hide it, so only `factory.toml` is read.
"""

import tomllib
from collections.abc import Mapping
from pathlib import Path
from typing import Any

PIN_KEY = "claude_code_version"
# The default of `factory.toml`, used when the product repo holds no config yet.
DEFAULT_PIN = "2.1.308"


def pin_from_toml(text: str) -> str | None:
    """The `claude_code_version` of one `factory.toml`; None when it is unreadable or empty."""
    try:
        document: Any = tomllib.loads(text)
    except tomllib.TOMLDecodeError, ValueError:
        return None
    if not isinstance(document, Mapping):
        return None
    value = document.get(PIN_KEY)
    return value if isinstance(value, str) and value.strip() else None


def factory_toml(cwd: Path, config_directory: Path) -> Path:
    """The product repo's `factory.toml`, else the runtime default the CLI ships."""
    for folder in (cwd, *cwd.parents):
        candidate = folder / ".factory-runtime" / "config" / "factory.toml"
        if candidate.is_file():
            return candidate
    return config_directory / "factory.toml"


def pin_of(cwd: Path, config_directory: Path) -> str:
    """The pin of the product repo, the runtime default, or the pinned default when neither answers."""
    path = factory_toml(cwd, config_directory)
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        return DEFAULT_PIN
    return pin_from_toml(text) or DEFAULT_PIN
