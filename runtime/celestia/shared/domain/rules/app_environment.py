"""AD-22: the one file that carries the app's secrets to the App Validator's shell.

The runner writes it and the Validator sources it, so a value with a space, a quote or a `$` must stay
one assignment: `shlex.quote` makes it one, and `set -a` around the `source` exports every name.
"""

import re
import shlex
from collections.abc import Mapping

APP_ENV_NAME = "app.env"
# A name the shell can assign: `set -a` on a name with a space breaks the source, and `$(…)` runs code.
ENV_NAME = re.compile(r"[A-Z_][A-Z0-9_]*")


def app_env_text(values: Mapping[str, str]) -> str:
    """One `NAME=<quoted value>` line per key, and `""` for no keys, so an empty run writes no file."""
    return "".join(f"{name}={shlex.quote(value)}\n" for name, value in values.items())


def is_env_name(name: str) -> bool:
    """True when `set -a` can assign this name: upper-case letters, digits and `_`, not starting with a digit."""
    return ENV_NAME.fullmatch(name) is not None
