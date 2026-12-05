"""D12: `gh` writes belong to the runner; a `PreToolUse` tripwire denies them."""

import re
import shlex
from collections.abc import Iterator
from enum import StrEnum

# The subcommands of these groups that only read. Any other subcommand writes, and a group or a
# subcommand a newer `gh` adds is denied until this table learns it.
READ_SUBCOMMANDS = {
    "pr": frozenset({"view", "list", "status", "diff", "checks"}),
    "issue": frozenset({"view", "list", "status"}),
    "release": frozenset({"view", "list", "download"}),
    "repo": frozenset({"view", "list", "clone"}),
    "label": frozenset({"list"}),
    "workflow": frozenset({"view", "list"}),
    "run": frozenset({"view", "list"}),
}
# Words that start a new command. `shlex` returns them as their own token, also when glued: `x&&gh`.
SEPARATORS = frozenset({";", ";;", "&", "&&", "|", "||", "|&", "(", ")", "{", "}", "!", "then", "else", "do"})
# A command that runs another command in command position.
WRAPPERS = frozenset({"sudo", "env", "time", "nohup"})
# Shells whose `-c` words hold another command line.
SHELLS = frozenset({"sh", "bash"})
# `gh` global flags that take the next word as their value.
VALUE_FLAGS = frozenset({"-R", "--repo"})
METHOD_FLAGS = ("-X", "--method")
READ_METHOD = "GET"
# A heredoc opener: `<<`, an optional `-`, and a bare or quoted closing word. `<file` and `<<<` stay.
HEREDOC = re.compile(r"<<(-?)(?:'([^']*)'|\"([^\"]*)\"|([A-Za-z0-9_]+))")
# One follow of a nested shell's command line; a second level is not followed.
NESTED_DEPTH = 1


class GhCommand(StrEnum):
    """What a `Bash` command line does: a `gh` write, a read, or a line the guard cannot parse."""

    WRITE = "write"
    READ = "read"
    UNPARSEABLE = "unparseable"


def gh_command(command: str) -> GhCommand:
    """Whether any command of the line runs a `gh` call that writes to GitHub (D12).

    `gh` counts in command position when it is the first word of a command (a `;`, `&&` or `|` starts
    the next one, also when it is glued to the word before), after leading `NAME=value` assignments,
    or after a wrapper (`sudo`, `env`, `time`, `nohup`) and its flag words. A wrapper flag that takes
    a value (`sudo -u root gh …`) is not followed, and quoting is not resolved beyond `shlex`.

    A heredoc body is data: its text is dropped before the line is lexed, so an apostrophe or a `gh`
    call in prose counts for nothing. `sh -c` and `bash -c` are lexed once more, so a wrapped write is
    still caught, but a second nested shell is not followed. A line this parser cannot read (an
    unclosed quote or heredoc) answers `unparseable`, never `write`: the hook names that answer.
    """
    return _verdict(command, depth=0)


def _verdict(command: str, depth: int) -> GhCommand:
    text = _without_heredocs(command)
    if text is None:
        return GhCommand.UNPARSEABLE
    try:
        words = _words(text)
    except ValueError:
        return GhCommand.UNPARSEABLE
    verdicts = [_command_verdict(command_words, depth) for command_words in _commands(words)]
    if GhCommand.WRITE in verdicts:
        return GhCommand.WRITE
    if GhCommand.UNPARSEABLE in verdicts:
        return GhCommand.UNPARSEABLE
    return GhCommand.READ


def _without_heredocs(command: str) -> str | None:
    """The line with every heredoc body dropped, or None when a heredoc has no closing word.

    Detection is textual and line based: an opener on a line takes the next lines as its body until the
    first one that is exactly the closing word. `<<-` strips leading tabs from the closing word's line.
    """
    lines = command.split("\n")
    kept: list[str] = []
    index = 0
    while index < len(lines):
        line = lines[index]
        kept.append(line)
        index += 1
        for dash, single, double, bare in HEREDOC.findall(line):
            word = single or double or bare
            while index < len(lines):
                body = lines[index]
                index += 1
                if (body.lstrip("\t") if dash else body) == word:
                    break
            else:
                return None
    return "\n".join(kept)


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


def _command_verdict(words: list[str], depth: int) -> GhCommand:
    command = _after_prefix(words)
    if not command:
        return GhCommand.READ
    name = command[0].rsplit("/", 1)[-1]
    if name in SHELLS:
        if depth >= NESTED_DEPTH:
            return GhCommand.READ
        nested = _shell_line(command[1:])
        return GhCommand.READ if nested is None else _verdict(nested, depth + 1)
    if name != "gh":
        return GhCommand.READ
    group, arguments = _group(command[1:])
    if group is None:
        return GhCommand.READ
    if group == "api":
        return GhCommand.WRITE if _method(arguments) != READ_METHOD else GhCommand.READ
    if group not in READ_SUBCOMMANDS:
        return GhCommand.WRITE
    subcommand = _first_word(arguments)
    if subcommand is None or subcommand in READ_SUBCOMMANDS[group]:
        return GhCommand.READ
    return GhCommand.WRITE


def _shell_line(arguments: list[str]) -> str | None:
    """The command line a `sh`/`bash` call runs with `-c` (also `-lc`, `-ec`); None when it runs a file."""
    for index, word in enumerate(arguments):
        if word.startswith("-") and not word.startswith("--") and "c" in word[1:]:
            return arguments[index + 1] if index + 1 < len(arguments) else None
        if not word.startswith("-"):
            return None
    return None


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
