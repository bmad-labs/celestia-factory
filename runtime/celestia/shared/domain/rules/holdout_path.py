"""AD-10: the Holdout Scenarios folder, which no `celestia` command serves.

The runner runs outside the sandbox, so it is the one part of the Factory that can refuse a holdout path
in a command (AD-10). The guard on disk is a tripwire; this rule is the refusal.
"""

import re
import shlex
from collections.abc import Iterable, Mapping
from typing import Any

# The Blueprint's own folder, without the leading `.ai-aftifacts/` so an absolute path matches too.
HOLDOUT_FOLDER = "planning-artifacts/holdouts"
# A relative path names the folder without the Blueprint prefix. Only a path that starts with the
# folder, or names it after a shell boundary, matches: a wildcard segment such as `**/holdouts/` is a
# pattern, not a path into the real folder, and the boundary keeps a name such as `staging-holdouts/` out.
BARE_FOLDER = re.compile(r"(?:^|(?<=[\s\"'=:]))(?:\./)?holdouts/")
# A `Bash` alert records the command's first word, never its text (AD-10), so only the tool can say the
# command named the folder: the rule fires for `Bash` on no other call.
COMMAND_TOOL = "Bash"


def is_holdout(text: str) -> bool:
    """True when `text` names a path under the Blueprint's holdout folder; the comparison folds case."""
    normalized = text.replace("\\", "/").casefold()
    return HOLDOUT_FOLDER in normalized or BARE_FOLDER.search(normalized) is not None


def strip_exclude_pathspecs(command: str) -> str:
    """The command without the pathspec words that exclude the holdout folder, so they name no read.

    Git spells an exclude pathspec `:!<path>` or `:(exclude)<path>`; the path after it is what a
    command skips, never what it reads (AD-10). A command the shell words cannot parse is filtered by
    whitespace instead, because the guard must still answer.
    """
    try:
        words = shlex.split(command)
    except ValueError:
        words = command.split()
    return " ".join(word for word in words if not _is_exclude_pathspec(word))


EXCLUDE_MAGIC = re.compile(r":(?:!|\([^)]*\bexclude\b[^)]*\))")


def _is_exclude_pathspec(word: str) -> bool:
    return EXCLUDE_MAGIC.match(word) is not None


def alert_names_holdout(tool: str, target: str) -> bool:
    """True when a `holdout-read` alert's call named the folder, and False for a scan that only reached it.

    A `Read`, `Grep` or `Glob` alert carries the path or pattern that matched, so the target says it; a
    `Bash` alert carries the command's first word, so its rule alone says it. A scan refused for reaching
    the folder carries its own path, which names no holdout.
    """
    return tool == COMMAND_TOOL or is_holdout(target)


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
