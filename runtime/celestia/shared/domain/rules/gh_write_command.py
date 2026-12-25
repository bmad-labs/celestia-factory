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
CONDITIONS = frozenset({"if", "elif", "while", "until"})
# `shlex` returns neighbouring operators as one token, such as `);`. A token of these characters starts a
# new command when more than redirections is left of it, so `>&` and `&>>` do not, and `<(` does.
OPERATOR = re.compile(r"[();&|<>]+")
REDIRECTION = re.compile(r"&>>?|[<>]&|>\||[<>]+")
# A command that runs another command in command position.
WRAPPERS = frozenset({"sudo", "env", "time", "nohup"})
# Shells whose `-c` words hold another command line.
SHELLS = frozenset({"sh", "bash", "zsh", "dash", "ksh"})
# Shell flags that take the next word as their value, unless that word is a `-c` flag: `-O` is
# value-less in zsh and `-o` is value-less in ksh, so `zsh -O -c '…'` keeps its `-c`.
SHELL_VALUE_FLAGS = frozenset({"-o", "-O", "--rcfile", "--init-file", "--init-command"})
# `gh` global flags that take the next word as their value.
VALUE_FLAGS = frozenset({"-R", "--repo"})
METHOD_FLAGS = ("-X", "--method")
READ_METHOD = "GET"
# `gh api` sends a POST when one of these stands there and no method does (`gh api --help`).
BODY_FLAGS = ("--field", "--raw-field", "--input")
# `-i` takes no value, so it can stand glued in front of another short flag: `-iX PUT`.
GLUED_INCLUDE = re.compile(r"^-i+(?=[XfF])")
# One follow of a nested shell's command line; a second level is not followed.
NESTED_DEPTH = 1
# Characters that end a bare heredoc delimiter word.
DELIMITER_END = frozenset(" \t\n;|&<>()")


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

    A physical line is one command line, so a newline separates commands; a backslash before the newline
    joins the next line, and so does a quote the line leaves open. Heredoc bodies are data: their text is
    dropped before a line is judged, so an apostrophe or a `gh` call in prose counts for nothing. Only a
    `<<` the shell reads opens a body: one that is unquoted, unescaped, outside arithmetic (`$((…))`,
    `$[…]`) and not a here-string (`<<<`). `sh -c` and `bash -c` (also `zsh`, `dash`, `ksh`, with flags
    in front) are lexed once more, so a wrapped write is still caught, but a second nested shell is not
    followed. A line with no write that this parser cannot read (an unclosed quote or heredoc) answers
    `unparseable`, never `write`: the hook names that answer.
    """
    return _verdict(command, depth=0)


def _verdict(command: str, depth: int) -> GhCommand:
    lines = _line_words(command)
    if lines is None:
        return GhCommand.UNPARSEABLE
    # The wide split also cuts inside one command, at the `))` of `$((n))`, and a method flag behind the cut
    # is lost; the narrow split keeps it. So a write that either split finds is a write.
    verdicts = [
        _command_verdict(command_words, depth)
        for words in lines
        for wide in (False, True)
        for command_words in _commands(words, wide=wide)
    ]
    if GhCommand.WRITE in verdicts:
        return GhCommand.WRITE
    if GhCommand.UNPARSEABLE in verdicts:
        return GhCommand.UNPARSEABLE
    return GhCommand.READ


def program_calls(command: str) -> Iterator[list[str]]:
    """The words of each command the line runs, its program first, read the way `gh_command` reads it.

    A line this parser cannot read gives nothing, because `gh_command` answers `unparseable` for it.
    """
    yield from _program_calls(command, depth=0)


def _program_calls(command: str, depth: int) -> Iterator[list[str]]:
    for words in _line_words(command) or ():
        for command_words in _commands(words):
            call = _after_prefix(command_words)
            if not call:
                continue
            yield call
            nested = (
                _shell_line(call[1:])
                if call[0].rsplit("/", 1)[-1] in SHELLS and depth < NESTED_DEPTH
                else None
            )
            if nested is not None:
                yield from _program_calls(nested, depth + 1)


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
        openers = _openers(line)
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
    """One logical line: an odd trailing `\\` joins the next line, and so does a quote left open."""
    line = physical[index]
    index += 1
    trail = _backslash_trail(line)
    while trail % 2 == 1 and index < len(physical):
        line = line[:-1] + physical[index]
        index += 1
        trail = _backslash_trail(line)
    while (left_open := _left_open(line)) is not None and index < len(physical):
        # Only the same quote closes an open one, so a line without it needs no new parse of the whole.
        start = index
        while index < len(physical) - 1 and left_open not in physical[index]:
            index += 1
        index += 1
        line = "\n".join([line, *physical[start:index]])
    return line, index


def _backslash_trail(line: str) -> int:
    """How many backslashes end the line; two escape each other, so only an odd count continues it."""
    return len(line) - len(line.rstrip("\\"))


def _left_open(line: str) -> str | None:
    """The quote the line leaves open, an empty text for a last lone `\\`, or None for a whole line."""
    lexer = _lexer(line)
    try:
        list(lexer)
    except ValueError:
        return lexer.state if lexer.state in lexer.quotes else ""
    return None


def _openers(line: str) -> list[tuple[str, bool]] | None:
    """Each heredoc opener's closing word and whether it is the attached `<<-`; None for no word.

    The scan reads the raw line, because `shlex` strips the quoting and escaping that decide whether a
    `<<` is an operator. A `<<` inside `'…'` or `"…"`, after a backslash, inside `$((…))` or `$[…]`, or
    as part of a here-string (`<<<`) is text, as are comments. A quoted delimiter keeps its text
    (`<<'MD'` gives `MD`), and only the attached dash strips tabs later (`<<-EOF`); `<<'-EOF'` keeps its
    dash.
    """
    found: list[tuple[str, bool]] = []
    index = 0
    while index < len(line):
        char = line[index]
        if char == "\\":
            index += 2
            continue
        if char in ("'", '"'):
            index = _after_quote(line, index, char)
            continue
        if char == "#" and _starts_word(line, index):
            break
        if line.startswith("$[", index):
            index = _after_group(line, index + 2, "]")
            continue
        if line.startswith("${", index):
            index = _after_braces(line, index + 2)
            continue
        if line.startswith("$((", index):
            index = _after_arithmetic(line, index + 1)
            continue
        if line.startswith("((", index):
            index = _after_arithmetic(line, index)
            continue
        if line.startswith("<<<", index):
            index += 3
            continue
        if line.startswith("<<", index):
            delimiter, dash, index = _delimiter(line, index + 2)
            if delimiter is None:
                return None
            found.append((delimiter, dash))
            continue
        index += 1
    return found


def _after_quote(line: str, index: int, quote: str) -> int:
    """The index after the closing quote; the line's lex already proved every quote closes."""
    index += 1
    while index < len(line):
        if quote == '"' and line[index] == "\\":
            index += 2
            continue
        if line[index] == quote:
            return index + 1
        index += 1
    return index


def _after_group(line: str, index: int, close: str) -> int:
    """The index after the first `close`; an unclosed group takes the rest of the line."""
    end = line.find(close, index)
    return len(line) if end < 0 else end + 1


def _after_braces(line: str, index: int) -> int:
    """The index after the `}` that closes a `${…}` expansion; an unclosed one takes the line's rest."""
    depth = 1
    while index < len(line):
        char = line[index]
        if char == "\\":
            index += 2
            continue
        if char == "{":
            depth += 1
        elif char == "}":
            depth -= 1
            if depth == 0:
                return index + 1
        index += 1
    return index


def _after_arithmetic(line: str, index: int) -> int:
    """The index after the `))` that closes the arithmetic expansion whose first `(` is at `index`."""
    depth = 0
    while index < len(line):
        char = line[index]
        if char == "\\":
            index += 2
            continue
        if char == "(":
            depth += 1
        elif char == ")":
            depth -= 1
            if depth == 0:
                return index + 1
        index += 1
    return index


def _delimiter(line: str, index: int) -> tuple[str | None, bool, int]:
    """The closing word after a `<<`, whether the dash was attached, and the index after the word."""
    dash = False
    if index < len(line) and line[index] == "-":
        dash = True
        index += 1
    while index < len(line) and line[index] in " \t":
        index += 1
    word: list[str] = []
    while index < len(line):
        char = line[index]
        if char in ("'", '"'):
            close = line.find(char, index + 1)
            word.append(line[index + 1 : close] if close >= 0 else line[index + 1 :])
            index = len(line) if close < 0 else close + 1
            continue
        if char == "\\":
            if index + 1 < len(line):
                word.append(line[index + 1])
            index += 2
            continue
        if char in DELIMITER_END:
            break
        word.append(char)
        index += 1
    delimiter = "".join(word)
    return (delimiter or None), dash, index


def _starts_word(line: str, index: int) -> bool:
    """True when a `#` at `index` begins a comment, as the shell reads it at the start of a word."""
    return index == 0 or line[index - 1] in " \t\n;|&("


def _words(command: str) -> list[str]:
    """The words with the shell operators as their own tokens, so `x&&gh` gives `x`, `&&`, `gh`."""
    return list(_lexer(command))


def _lexer(command: str) -> shlex.shlex:
    lexer = shlex.shlex(command, posix=True, punctuation_chars=True)
    lexer.whitespace_split = True
    return lexer


def _commands(words: list[str], *, wide: bool = True) -> Iterator[list[str]]:
    """The words of each command; `wide` also splits at joined operators and at `CONDITIONS`."""
    current: list[str] = []
    for word in words:
        if word in SEPARATORS or (wide and _wide_separator(word)):
            yield current
            current = []
            continue
        current.append(word)
    yield current


def _wide_separator(word: str) -> bool:
    if OPERATOR.fullmatch(word):
        return bool(REDIRECTION.sub("", word))
    return word in CONDITIONS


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
        return GhCommand.WRITE if _api_writes(arguments) else GhCommand.READ
    if group not in READ_SUBCOMMANDS:
        return GhCommand.WRITE
    subcommand = _first_word(arguments)
    if subcommand is None or subcommand in READ_SUBCOMMANDS[group]:
        return GhCommand.READ
    return GhCommand.WRITE


def _shell_line(arguments: list[str]) -> str | None:
    """The command line a shell runs with `-c` (also `-ce`, `-lc`, `-c'…'`); None for a script file."""
    index = 0
    while index < len(arguments):
        word = arguments[index]
        if word in SHELL_VALUE_FLAGS:
            # `bash -o pipefail -c …` takes the value; `zsh -O -c …` and `ksh -o -c …` do not.
            takes_value = index + 1 < len(arguments) and not _command_flag(arguments[index + 1])
            index += 2 if takes_value else 1
            continue
        if word.startswith("--"):
            index += 1
            continue
        if word.startswith("-"):
            if "c" in word[1:]:
                glued = word[2:] if word.startswith("-c") and " " in word[2:] else ""
                if glued:
                    return glued
                return arguments[index + 1] if index + 1 < len(arguments) else None
            index += 1
            continue
        return None
    return None


def _command_flag(word: str) -> bool:
    """True for a shell flag word that names `-c`, such as `-c`, `-ce` or `-lc`."""
    return word.startswith("-") and not word.startswith("--") and "c" in word[1:]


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


def _api_writes(arguments: list[str]) -> bool:
    """True when `gh api` names a method other than GET, or names none and sends a field or a body."""
    methods: list[str] = []
    has_body = False
    for index, argument in enumerate(arguments):
        word = GLUED_INCLUDE.sub("-", argument)
        if word in METHOD_FLAGS:
            methods.extend(arguments[index + 1 : index + 2])
        elif word.startswith("--method="):
            methods.append(word.split("=", 1)[1])
        elif word.startswith("-X"):
            methods.append(word[2:])
        elif word.startswith(("-f", "-F")) or word.split("=", 1)[0] in BODY_FLAGS:
            has_body = True
    if methods:
        return any(method.upper() != READ_METHOD for method in methods)
    return has_body


def _first_word(arguments: list[str]) -> str | None:
    return next((word for word in arguments if not word.startswith("-")), None)
