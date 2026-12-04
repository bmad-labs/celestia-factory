"""The Agent half of the `celestia` CLI: local help, then one JSON-RPC call per command (D20).

The help and the field types come from `_api.json` through the generated catalog, so the CLI prints the
same contract the design package holds and never reads the design folder (D19).
"""

import io
import json
import select
from collections.abc import Mapping, Sequence
from typing import Any, TextIO

from celestia.shared.domain.rules.agent_commands import AgentCommand, field_of, flag

HELP_FLAGS = ("-h", "--help")
# The texts a `boolean` field takes from the command line.
BOOLEANS: Mapping[str, bool] = {"true": True, "false": False}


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
    """The one JSON object on stdin; None when stdin is a terminal, empty, or holds no ready data."""
    if source.isatty():
        return None
    if not _input_ready(source):
        return None
    text = source.read().strip()
    if not text:
        return None
    try:
        document = json.loads(text)
    except ValueError:
        raise InputError(f"The {name} input is not JSON") from None
    if not isinstance(document, dict):
        raise InputError(f"The {name} input must be one JSON object")
    return document


def _input_ready(source: TextIO) -> bool:
    """Whether reading `source` returns at once; a stream with no file descriptor cannot block."""
    try:
        descriptor = source.fileno()
    except AttributeError, io.UnsupportedOperation:
        return True
    except OSError, ValueError:
        return False
    try:
        return bool(select.select([descriptor], [], [], 0)[0])
    except OSError, ValueError:
        return False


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
