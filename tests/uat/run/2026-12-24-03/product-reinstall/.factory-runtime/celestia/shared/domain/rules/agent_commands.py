"""The `celestia` Agent commands, in the shape the CLI and the runner share (D19, D20).

`agent_command_catalog` is generated from `designs/03-ingress-api/_api.json`; this module gives it the
type, the lookup by command words, and the one Role rule the runner applies.
"""

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.agent_command_catalog import COMMANDS as CATALOG

AGENT_PREFIX = "agent."


@dataclass(frozen=True)
class AgentCommand:
    """One `celestia` command: its words, its method, the Roles that may call it and its contract."""

    command: str
    method: str
    description: str
    roles: frozenset[Role]
    schema: Mapping[str, Any]
    errors: tuple[tuple[str, str], ...]

    @property
    def words(self) -> tuple[str, ...]:
        """The words after `celestia`: `("diary", "add")`."""
        return tuple(self.command.split()[1:])


COMMANDS: tuple[AgentCommand, ...] = tuple(
    AgentCommand(
        command=str(entry["command"]),
        method=str(entry["method"]),
        description=str(entry["description"]),
        roles=frozenset(Role(role) for role in entry["roles"]),
        schema=entry["schema"],
        errors=tuple(entry["errors"]),
    )
    for entry in CATALOG
)
METHODS: Mapping[str, AgentCommand] = {command.method: command for command in COMMANDS}


def command_at(argv: Sequence[str]) -> AgentCommand | None:
    """The command whose words start `argv`, longest first; None for a command the CLI does not serve."""
    words = tuple(argv)
    matches = [command for command in COMMANDS if words[: len(command.words)] == command.words]
    return max(matches, key=lambda command: len(command.words), default=None)


def may_call(role: Role | None, method: str) -> bool:
    """True when `role` may call `method`; a method the catalog does not list is allowed to no Role."""
    command = METHODS.get(method)
    return command is not None and role in command.roles


def flag(field: str) -> str:
    """The flag of a field: `request_id` is `--request-id`."""
    return f"--{field.replace('_', '-')}"


def field_of(flag_name: str) -> str:
    """The field a flag names: `--request-id` is `request_id`."""
    return flag_name.removeprefix("--").replace("-", "_")
