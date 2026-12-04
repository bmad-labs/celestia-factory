"""The Agent half of the `celestia` CLI: local help, then one JSON-RPC call per command (D20).

The help and the field types come from `_api.json` through the generated catalog, so the CLI prints the
same contract the design package holds and never reads the design folder (D19).
"""

import io
import json
import os
import select
import stat
from collections.abc import Mapping, Sequence
from typing import Any, TextIO

from celestia.shared.domain.rules.agent_commands import AgentCommand, field_of, flag

HELP_FLAGS = ("-h", "--help")
# The texts a `boolean` field takes from the command line.
BOOLEANS: Mapping[str, bool] = {"true": True, "false": False}
# A pipe or socket is drained only up to this size; every Factory request is far smaller.
STDIN_LIMIT = 1024 * 1024
_READ_CHUNK = 65536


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
    text = (_stdin_text(source, name) or "").strip()
    if not text:
        return None
    try:
        document = json.loads(text)
    except ValueError:
        raise InputError(f"The {name} input is not JSON") from None
    if not isinstance(document, dict):
        raise InputError(f"The {name} input must be one JSON object")
    return document


def _stdin_text(source: TextIO, name: str) -> str | None:
    """The text on stdin, with no blocking call on a pipe or a socket.

    A regular file and a stream with no descriptor return at once, so `read()` is safe there. A pipe or
    a socket is drained with `os.read` only while `select` says bytes are ready, up to `STDIN_LIMIT`;
    an object that is not whole after the drain is refused, never waited for.
    """
    try:
        if source.isatty():
            return None
        descriptor = source.fileno()
    except AttributeError, io.UnsupportedOperation:
        return source.read()
    except OSError, ValueError:
        return None
    try:
        if stat.S_ISREG(os.fstat(descriptor).st_mode):
            return source.read()
    except OSError:
        return None
    return _drained_text(descriptor, name)


def _drained_text(descriptor: int, name: str) -> str:
    """The bytes ready on `descriptor` now, decoded; stops at `STDIN_LIMIT` and never waits."""
    chunks: list[bytes] = []
    total = 0
    while total < STDIN_LIMIT:
        try:
            if not select.select([descriptor], [], [], 0)[0]:
                break
            chunk = os.read(descriptor, min(_READ_CHUNK, STDIN_LIMIT - total))
        except OSError, ValueError:
            break
        if not chunk:
            break
        chunks.append(chunk)
        total += len(chunk)
    try:
        return b"".join(chunks).decode("utf-8")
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
