"""AD-10: the Holdout Scenarios folder, which no `celestia` command serves.

The runner runs outside the sandbox, so it is the one part of the Factory that can refuse a holdout path
in a command (AD-10). The guard on disk is a tripwire; this rule is the refusal.
"""

from collections.abc import Iterable, Mapping
from typing import Any

# The Blueprint's own folder, without the leading `.ai-aftifacts/` so an absolute path matches too.
HOLDOUT_FOLDER = "planning-artifacts/holdouts"


def is_holdout(text: str) -> bool:
    """True when `text` names a path under the Blueprint's holdout folder; the comparison folds case."""
    return HOLDOUT_FOLDER in text.replace("\\", "/").casefold()


def first_holdout(value: Any) -> str | None:
    """The first path or ref under the holdout folder in `value`, nested lists and objects included."""
    if isinstance(value, str):
        return value if is_holdout(value) else None
    if isinstance(value, Mapping):
        return _first(value.values())
    if isinstance(value, Iterable) and not isinstance(value, bytes):
        return _first(value)
    return None


def _first(values: Iterable[Any]) -> str | None:
    for item in values:
        found = first_holdout(item)
        if found is not None:
            return found
    return None
