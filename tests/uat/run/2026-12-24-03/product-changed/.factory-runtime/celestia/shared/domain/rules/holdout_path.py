"""AD-10: the Holdout Scenarios folder, which no `celestia` command serves.

The runner runs outside the sandbox, so it is the one part of the Factory that can refuse a holdout path
in a command (AD-10). The guard on disk is a tripwire; this rule is the refusal.
"""

import re
import shlex
from collections.abc import Iterable, Mapping
from typing import Any

# A relative path can name the folder by its last segment alone. Only a path that starts with that
# segment, or names it after a shell boundary, matches: a wildcard segment such as `**/holdouts/` is a
# pattern, not a path into the real folder, and the boundary keeps a name such as `staging-holdouts/` out.
_BOUNDARY = r"(?:^|(?<=[\s\"'=:]))(?:\./)?"
_PATH_BOUNDARY = r"(?:^|(?<=[\s\"'=:/]))(?:\./)?"
# A `Bash` alert records the command's first word, never its text (AD-10), so only the tool can say the
# command named the folder: the rule fires for `Bash` on no other call.
COMMAND_TOOL = "Bash"


def is_holdout(text: str, folder: str) -> bool:
    """True when `text` names a path under `folder`, the layout's holdouts folder; the comparison folds case.

    The whole folder matches at the start, after a `/` or after a shell boundary, so an absolute path
    matches whatever the folder's depth. The folder's last two segments also match anywhere, for a path
    written from inside the artifact root, and its last segment matches at the start or after a shell
    boundary, for a path written from inside the planning folder.
    """
    normalized = text.replace("\\", "/").casefold()
    folder = folder.casefold()
    parts = folder.split("/")
    if re.search(f"{_PATH_BOUNDARY}{re.escape(folder)}/", normalized) is not None:
        return True
    if len(parts) > 1 and "/".join(parts[-2:]) in normalized:
        return True
    return re.search(f"{_BOUNDARY}{re.escape(parts[-1])}/", normalized) is not None


def strip_exclude_pathspecs(command: str) -> str:
    """The command without the pathspec words that exclude the holdout folder, so they name no read.

    Git spells an exclude pathspec `:!<path>` or `:(exclude)<path>`, and the magic list may hold other
    names beside `exclude`; the path after it is what a command skips, never what it reads (AD-10). A
    nested shell (`bash -c "... ':!<path>'"`) keeps its inner command as one word, so that word is
    filtered again. A command the shell words cannot parse is filtered by whitespace instead, because
    the guard must still answer.
    """
    try:
        words = shlex.split(command)
    except ValueError:
        words = command.split()
    cleaned = []
    for word in words:
        if _is_exclude_pathspec(word):
            continue
        if " " in word:
            word = strip_exclude_pathspecs(word)
        cleaned.append(word)
    return " ".join(cleaned)


def _is_exclude_pathspec(word: str) -> bool:
    """True for `:!<path>` and a `:(...)` magic list with `exclude` as one whole item.

    `:(attr:exclude)` names an attribute, not the exclude magic, so it is not an exclude pathspec.
    """
    if word.startswith((":!", ":^")):
        return True
    if not word.startswith(":("):
        return False
    end = word.find(")")
    if end == -1:
        return False
    return any(part == "exclude" for part in word[2:end].split(","))


def alert_names_holdout(tool: str, target: str, folder: str) -> bool:
    """True when a `holdout-read` alert's call named the folder, and False for a scan that only reached it.

    A `Read`, `Grep` or `Glob` alert carries the path or pattern that matched, so the target says it; a
    `Bash` alert carries the command's first word, so its rule alone says it. A scan refused for reaching
    the folder carries its own path, which names no holdout.
    """
    return tool == COMMAND_TOOL or is_holdout(target, folder)


def first_holdout(value: Any, folder: str) -> str | None:
    """The first path or ref under `folder` in `value`, nested lists and objects included."""
    if isinstance(value, str):
        return value if is_holdout(value, folder) else None
    if isinstance(value, Mapping):
        return _first(value.values(), folder)
    if isinstance(value, Iterable) and not isinstance(value, bytes):
        return _first(value, folder)
    return None


def _first(values: Iterable[Any], folder: str) -> str | None:
    for item in values:
        found = first_holdout(item, folder)
        if found is not None:
            return found
    return None
