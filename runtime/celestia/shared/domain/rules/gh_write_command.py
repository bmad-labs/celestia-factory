"""D12: `gh` writes belong to the runner; a `PreToolUse` tripwire denies them."""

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
SHELLS = frozenset({"sh", "bash", "zsh", "dash", "ksh"})
# Shell flags that take the next word as their value, so `bash -o pipefail -c '…'` still finds `-c`.
SHELL_VALUE_FLAGS = frozenset({"-o", "-O", "-C", "--rcfile", "--init-file", "--init-command"})
# `gh` global flags that take the next word as their value.
VALUE_FLAGS = frozenset({"-R", "--repo"})
METHOD_FLAGS = ("-X", "--method")
READ_METHOD = "GET"
# One follow of a nested shell's command line; a second level is not followed.
NESTED_DEPTH = 1
ARITHMETIC_OPEN = "(("
ARITHMETIC_CLOSE = "))"


class GhCommand(StrEnum):
    """What a `Bash` command line does: a `gh` write, a read, or a line the guard cannot parse."""

    WRITE = "write"
    READ = "read"
    UNPARSEABLE = "unparseable"


def gh_command(command: str) -> GhCommand:
    """Whether any command of the line runs a `gh` call that writes to GitHub (D12).

    `gh` counts in command position when it is the first word of a command (a `;`, `&&`, a newline or
    a `|` starts the next one, also when it is glued to the word before), after leading `NAME=value`
    assignments, or after a wrapper (`sudo`, `env`, `time`, `nohup`) and its flag words. A wrapper flag
    that takes a value (`sudo -u root gh …`) is not followed, and quoting is not resolved beyond `shlex`.

    A heredoc body is data: its text is dropped before a line is judged, so an apostrophe or a `gh` call
    in prose counts for nothing. Only a `<<` the shell itself reads opens a heredoc; one inside a quoted
    word, a here-string (`<<<`) or an arithmetic shift (`$((1<<3))`) is ordinary text. `sh -c` and
    `bash -c` (also `zsh`, `dash`, `ksh`, with flags in front) are lexed once more, so a wrapped write is
    still caught, but a second nested shell is not followed. A line with no write that this parser cannot
    read (an unclosed quote or heredoc) answers `unparseable`, never `write`: the hook names that answer.
    """
    return _verdict(command, depth=0)


def _verdict(command: str, depth: int) -> GhCommand:
    lines = _line_words(command)
    if lines is None:
        return GhCommand.UNPARSEABLE
    verdicts = [
        _command_verdict(command_words, depth) for words in lines for command_words in _commands(words)
    ]
    if GhCommand.WRITE in verdicts:
        return GhCommand.WRITE
    if GhCommand.UNPARSEABLE in verdicts:
        return GhCommand.UNPARSEABLE
    return GhCommand.READ


def _line_words(command: str) -> list[list[str]] | None:
    """The words of each command line, with every heredoc body dropped; None when a line is unreadable.

    A physical line is one command line, so a newline separates commands; a trailing `\\` joins the
    next line, as the shell does. Heredoc openers come from the line's own tokens, so quoting, a
    here-string and an arithmetic shift need no second rule. A body ends at the first line that is
    exactly the closing word; `<<-` ignores leading tabs. An opener with no closing word is None.
    """
    physical = command.split("\n")
    lines: list[list[str]] = []
    index = 0
    while index < len(physical):
        line, index = _continued(physical, index)
        try:
            words = _words(line)
        except ValueError:
            return None
        openers = _heredocs(words)
        if openers is None:
            return None
        lines.append(words)
        for delimiter, dash in openers:
            while index < len(physical):
                body = physical[index]
                index += 1
                if (body.lstrip("\t") if dash else body) == delimiter:
                    break
            else:
                return None
    return lines


def _continued(physical: list[str], index: int) -> tuple[str, int]:
    """One logical line: a backslash joins the next line, and so does a quote the line leaves open."""
    line = physical[index]
    index += 1
    while line.endswith("\\") and index < len(physical):
        line = line[:-1] + physical[index]
        index += 1
    while not _readable(line) and index < len(physical):
        line = f"{line}\n{physical[index]}"
        index += 1
    return line, index


def _readable(line: str) -> bool:
    try:
        _words(line)
    except ValueError:
        return False
    return True


def _heredocs(words: list[str]) -> list[tuple[str, bool]] | None:
    """Each heredoc opener's closing word and whether it strips tabs; None when `<<` names no word.

    A `<<` inside arithmetic (`((` … `))`) is a shift, and shlex keeps `<<<` as its own token, so neither
    opens a body. Quoted delimiters arrive unquoted (`<<'MD'` gives `MD`) and `<<-EOF` gives `-EOF`, whose
    leading dash names the tab-stripping form.
    """
    found: list[tuple[str, bool]] = []
    arithmetic = 0
    index = 0
    while index < len(words):
        word = words[index]
        arithmetic = _arithmetic_depth(word, arithmetic)
        if word == "<<" and arithmetic == 0:
            if index + 1 >= len(words):
                return None
            delimiter = words[index + 1]
            dash = len(delimiter) > 1 and delimiter.startswith("-")
            found.append((delimiter[1:] if dash else delimiter, dash))
            index += 2
            continue
        index += 1
    return found


def _arithmetic_depth(word: str, depth: int) -> int:
    """The `((` … `))` nesting a token leaves behind, so a `<<` inside it is not an opener."""
    if ARITHMETIC_OPEN in word:
        return depth + 1
    if ARITHMETIC_CLOSE in word:
        return max(0, depth - 1)
    return depth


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
    """The command line a shell runs with `-c` (also `-lc`, `-ec`, `-c'…'`); None for a script file."""
    index = 0
    while index < len(arguments):
        word = arguments[index]
        if word in SHELL_VALUE_FLAGS:
            index += 2
            continue
        if word.startswith("--"):
            index += 1
            continue
        if word.startswith("-c"):
            if len(word) > 2:
                return word[2:]
            return arguments[index + 1] if index + 1 < len(arguments) else None
        if word.startswith("-"):
            if word.endswith("c"):
                return arguments[index + 1] if index + 1 < len(arguments) else None
            index += 1
            continue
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
