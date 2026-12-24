"""The Agent half of the `celestia` CLI: local help, then one JSON-RPC call per command (D20).

The help and the field types come from `_api.json` through the generated catalog, so the CLI prints the
same contract the design package holds and never reads the design folder (D19).
"""

import io
import json
import os
import select
import stat
import time
from collections.abc import Mapping, Sequence
from typing import Any, TextIO

from celestia.shared.domain.rules.agent_commands import AgentCommand, field_of, flag

HELP_FLAGS = ("-h", "--help")
# The texts a `boolean` field takes from the command line.
BOOLEANS: Mapping[str, bool] = {"true": True, "false": False}
# A pipe or socket is drained only up to this size; every Factory request is far smaller.
STDIN_LIMIT = 1024 * 1024
_READ_CHUNK = 65536
# A shell pipe writer may hold the bytes before the scheduler runs it, so the first poll waits this long
# for the first byte. Measured: a 20 KiB object written 50 ms after the reader opened was missed on 1 of
# 5 runs with a zero timeout.
STDIN_FIRST_BYTE_WAIT = 0.2
# A pipe holds about 64 KiB, so a larger object arrives in chunks and the reader can outrun the writer
# between two of them. This silence ends the drain, and EOF still ends it at once. Measured: a writer
# that paused 150 ms mid-object was refused as incomplete at 0.1 s.
STDIN_QUIET_WAIT = 0.5
# The whole drain stays under this, so even a stuck writer cannot reach the runner answer timeout.
STDIN_TOTAL_WAIT = 5.0


class InputError(Exception):
    """Input the CLI refuses before the call; the app answers it with `CF101`."""


def wants_help(command: AgentCommand, argv: Sequence[str]) -> bool:
    """True when `--help` or `-h` follows the command's own words."""
    return any(word in HELP_FLAGS for word in argv[len(command.words) :])


def help_text(command: AgentCommand) -> str:
    """The contract of one command, as `_api.json` holds it: description, input schema and errors."""
    properties = command.schema.get("properties") or {}
    lines = [
        f"{command.command} — {command.method}",
        "",
        command.description,
        "",
        "Input: one JSON object on stdin, or these flags. With any flag, stdin is not read.",
        *(f"  {flag(name)}  {_kind(schema)}" for name, schema in properties.items()),
        "",
        "Input schema:",
        json.dumps(command.schema, indent=2, ensure_ascii=False),
        "",
        "Errors:",
        *(f"  {code}  {message}" for code, message in command.errors),
    ]
    return "\n".join(lines)


def params_from(command: AgentCommand, argv: Sequence[str], source: TextIO) -> dict[str, Any]:
    """The params of one call: the flags when the call has any, else the object on stdin."""
    arguments = argv[len(command.words) :]
    if arguments:
        return _flag_params(command, arguments)
    return object_on_stdin(source, command.command.removeprefix("celestia ")) or {}


def object_on_stdin(source: TextIO, name: str) -> dict[str, Any] | None:
    """The one JSON object on stdin; None when stdin is a terminal, empty, closed, or holds no data."""
    drained = _stdin_text(source, name)
    if drained is None:
        return None
    text, complete = drained
    text = text.strip()
    if not text:
        return None
    try:
        document = json.loads(text)
    except ValueError:
        if not complete:
            raise InputError(f"The {name} input ended before the object was complete") from None
        raise InputError(f"The {name} input is not JSON") from None
    if not isinstance(document, dict):
        raise InputError(f"The {name} input must be one JSON object")
    return document


def _stdin_text(source: TextIO, name: str) -> tuple[str, bool] | None:
    """The text on stdin and whether the stream ended, with no blocking call on a pipe or a socket.

    A regular file and a stream with no descriptor return at once, so `read()` is safe there; a file is
    read up to `STDIN_LIMIT`, so it obeys the same size refusal as a pipe. A pipe or a socket is drained
    with `os.read` only after `select.poll` says bytes are ready, up to `STDIN_LIMIT`; `poll` has no
    `FD_SETSIZE` limit, so a duplicated high stdin descriptor still reads.
    """
    try:
        if source.isatty():
            return None
        descriptor = source.fileno()
    except AttributeError, io.UnsupportedOperation:
        return source.read(), True
    except OSError, ValueError:
        return None
    try:
        if stat.S_ISREG(os.fstat(descriptor).st_mode):
            text = source.read(STDIN_LIMIT + 1)
            if len(text) > STDIN_LIMIT:
                raise InputError(f"The {name} input is larger than the stdin limit of {STDIN_LIMIT} bytes")
            return text, True
    except OSError:
        return None
    return _drained_text(descriptor, source, name)


def _drained_text(descriptor: int, source: TextIO, name: str) -> tuple[str, bool] | None:
    """The bytes on `descriptor` and whether EOF ended the drain; None when it cannot be read.

    The first poll waits `STDIN_FIRST_BYTE_WAIT` for the first byte, then a quiet `STDIN_QUIET_WAIT`
    ends a stream whose writer has no more ready, and `STDIN_TOTAL_WAIT` bounds the whole drain. Text
    over `STDIN_LIMIT` is refused by size, not labelled bad JSON; text cut by a quiet window or the
    total bound is reported as incomplete, never waited for.
    """
    poller = select.poll()
    poller.register(descriptor, select.POLLIN)
    deadline = time.monotonic() + STDIN_TOTAL_WAIT
    chunks: list[bytes] = []
    total = 0
    complete = False
    wait = STDIN_FIRST_BYTE_WAIT
    while total <= STDIN_LIMIT:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            break
        try:
            ready = poller.poll(min(wait, remaining) * 1000)
        except OSError:
            return None
        if not ready:
            break
        try:
            chunk = os.read(descriptor, min(_READ_CHUNK, STDIN_LIMIT + 1 - total))
        except OSError:
            return None
        if not chunk:
            complete = True
            break
        chunks.append(chunk)
        total += len(chunk)
        wait = STDIN_QUIET_WAIT
    if total > STDIN_LIMIT:
        raise InputError(f"The {name} input is larger than the stdin limit of {STDIN_LIMIT} bytes")
    try:
        return b"".join(chunks).decode(getattr(source, "encoding", None) or "utf-8"), complete
    except UnicodeDecodeError:
        raise InputError(f"The {name} input is not JSON") from None


def _flag_params(command: AgentCommand, arguments: Sequence[str]) -> dict[str, Any]:
    properties = command.schema.get("properties") or {}
    params: dict[str, Any] = {}
    index = 0
    while index < len(arguments):
        word = arguments[index]
        index += 1
        if not word.startswith("--"):
            raise InputError(f"{word} is not a flag of {command.command}; run `{command.command} --help`")
        name, written, text = word.partition("=")
        field = field_of(name)
        if field not in properties:
            raise InputError(f"{name} is not a field of {command.command}; run `{command.command} --help`")
        if written:
            params[field] = _value(field, properties[field], text)
        elif _kind(properties[field]) == "boolean" and _has_no_value(arguments, index):
            params[field] = True
        elif index >= len(arguments):
            raise InputError(f"{name} needs a value; run `{command.command} --help`")
        else:
            params[field] = _value(field, properties[field], arguments[index])
            index += 1
    return params


def _has_no_value(arguments: Sequence[str], index: int) -> bool:
    return index >= len(arguments) or arguments[index].startswith("--")


def _value(field: str, schema: Mapping[str, Any], text: str) -> Any:
    """`text` as the field's JSON type, so a flag behaves like the same value on stdin."""
    kind = _kind(schema)
    if kind == "integer":
        try:
            return int(text)
        except ValueError:
            raise InputError(f"{flag(field)} must be a whole number, not {text!r}") from None
    if kind == "number":
        try:
            return float(text)
        except ValueError:
            raise InputError(f"{flag(field)} must be a number, not {text!r}") from None
    if kind == "boolean":
        return _boolean(field, text)
    if kind in ("array", "object"):
        try:
            return json.loads(text)
        except ValueError:
            raise InputError(f'{flag(field)} must be JSON, such as ["one", "two"]') from None
    return text


def _boolean(field: str, text: str) -> bool:
    if text.casefold() not in BOOLEANS:
        raise InputError(f"{flag(field)} takes true or false, not {text!r}")
    return BOOLEANS[text.casefold()]


def _kind(schema: Mapping[str, Any]) -> str:
    """The JSON type of a field; an enum without a type holds strings."""
    return str(schema.get("type") or "string")
