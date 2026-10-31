"""D12: `gh` writes belong to the runner; a `PreToolUse` tripwire denies them."""

import shlex
from collections.abc import Iterator

# The subcommands of these groups that only read. Any other subcommand writes, and a group or a
# subcommand a newer `gh` adds is denied until this table learns it.
READ_SUBCOMMANDS = {
    "pr": frozenset({"view", "list", "status", "diff", "checks"}),
    "issue": frozenset({"view", "list", "status"}),
    "release": frozenset({"view", "list", "download"}),
    "repo": frozenset({"view", "list", "clone"}),
    "label": frozenset({"list"}),
    "workflow": frozenset({"view", "list"}),
}
# Words that start a new command. `shlex` returns them as their own token, also when glued: `x&&gh`.
SEPARATORS = frozenset({";", ";;", "&", "&&", "|", "||", "|&", "(", ")", "{", "}", "!", "then", "else", "do"})
# A command that runs another command in command position.
WRAPPERS = frozenset({"sudo", "env", "time", "nohup"})
# `gh` global flags that take the next word as their value.
VALUE_FLAGS = frozenset({"-R", "--repo"})
METHOD_FLAGS = ("-X", "--method")
READ_METHOD = "GET"


def is_gh_write(command: str) -> bool:
    """True when any command of the line runs a `gh` call that writes to GitHub (D12).

    `gh` counts in command position when it is the first word of a command (a `;`, `&&` or `|` starts
    the next one, also when it is glued to the word before), after leading `NAME=value` assignments,
    or after a wrapper (`sudo`, `env`, `time`, `nohup`) and its flag words. A wrapper flag that takes
    a value (`sudo -u root gh …`) is not followed, and quoting is not resolved beyond `shlex`.
    """
    try:
        words = _words(command)
    except ValueError:
        # A command this parser cannot read is denied: the tripwire cannot tell what it would run.
        return True
    return any(_writes(command_words) for command_words in _commands(words))


def _words(command: str) -> list[str]:
    """The words with each shell operator as its own token, so `x&&gh` gives `x`, `&&`, `gh`."""
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    return list(lexer)


def _commands(words: list[str]) -> Iterator[list[str]]:
    current: list[str] = []
    for word in words:
        if word in SEPARATORS:
            yield current
            current = []
            continue
        current.append(word)
    yield current


def _writes(words: list[str]) -> bool:
    command = _after_prefix(words)
    if not command or command[0].rsplit("/", 1)[-1] != "gh":
        return False
    group, arguments = _group(command[1:])
    if group is None:
        return False
    if group == "api":
        return _method(arguments) != READ_METHOD
    if group not in READ_SUBCOMMANDS:
        return True
    subcommand = _first_word(arguments)
    return subcommand is not None and subcommand not in READ_SUBCOMMANDS[group]


def _after_prefix(words: list[str]) -> list[str]:
    """The words after the leading assignments, wrappers and the wrappers' flags (`GH=x sudo -E gh …`)."""
    index = 0
    while index < len(words):
        word = words[index]
        if _assignment(word) or word.rsplit("/", 1)[-1] in WRAPPERS or word.startswith("-"):
            index += 1
            continue
        break
    return words[index:]


def _assignment(word: str) -> bool:
    name, equals, _ = word.partition("=")
    return bool(equals) and name.isidentifier()


def _group(arguments: list[str]) -> tuple[str | None, list[str]]:
    """The subcommand group and the words after it; a global flag in front of the group is skipped."""
    index = 0
    while index < len(arguments) and arguments[index].startswith("-"):
        index += 2 if arguments[index] in VALUE_FLAGS else 1
    return (arguments[index], arguments[index + 1 :]) if index < len(arguments) else (None, [])


def _method(arguments: list[str]) -> str:
    """The method of `gh api`; GET when it names none."""
    for index, word in enumerate(arguments):
        if word in METHOD_FLAGS:
            return arguments[index + 1].upper() if index + 1 < len(arguments) else READ_METHOD
        if word.startswith("--method="):
            return word.split("=", 1)[1].upper()
        if word.startswith("-X") and len(word) > 2:
            return word[2:].upper()
    return READ_METHOD


def _first_word(arguments: list[str]) -> str | None:
    return next((word for word in arguments if not word.startswith("-")), None)
