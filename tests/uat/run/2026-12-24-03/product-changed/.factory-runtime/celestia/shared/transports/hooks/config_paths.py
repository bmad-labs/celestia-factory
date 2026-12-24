"""The config paths a guard protects, read without the full config load (AD-9, AD-4, AD-10)."""

import tomllib
from pathlib import Path

from celestia.shared.config.load_config import FACTORY_FILE
from celestia.shared.domain.types.guard_paths import GuardPaths
from celestia.shared.domain.types.product_layout import ProductLayout
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

# `configuration.md`: the defaults of the two keys when `factory.toml` does not name them.
DEFAULT_WIKI_PATH = "docs/wiki/"


def guard_paths(config_directory: Path) -> GuardPaths:
    """The two paths and the `[layout]` table of `factory.toml`.

    The runner checked the whole config at start, so a hook reads only these keys and needs no schema
    library. A file it cannot read, or a layout it cannot build, refuses the call: an unknown wiki path
    or Blueprint folder would be a hole in the guard.
    """
    try:
        with (config_directory / FACTORY_FILE).open("rb") as file:
            factory = tomllib.load(file)
    except (OSError, ValueError) as error:
        raise FactoryError(ErrorCode.CONFIG_INVALID, f"{FACTORY_FILE} cannot be read: {error}") from None
    try:
        layout = ProductLayout.from_document(factory.get("layout", {}))
    except (ValueError, TypeError) as error:
        raise FactoryError(ErrorCode.CONFIG_INVALID, f"{FACTORY_FILE}: {error}") from None
    return GuardPaths(
        _text(factory, "user_priorities_path", ""),
        _text(factory, "factory_wiki_path", DEFAULT_WIKI_PATH),
        layout,
    )


def _text(factory: dict, key: str, default: str) -> str:
    value = factory.get(key, default)
    return value if isinstance(value, str) else default
