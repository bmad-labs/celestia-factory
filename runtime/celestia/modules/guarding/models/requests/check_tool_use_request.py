from dataclasses import dataclass
from pathlib import Path
from typing import Any

from celestia.shared.domain.enums.role import Role
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

# The tools that write a file; `Bash` is checked for `gh` writes instead (05 hooks.md).
WRITE_TOOLS = frozenset({"Write", "Edit", "MultiEdit", "NotebookEdit"})
PATH_FIELDS = ("file_path", "path", "notebook_path")


@dataclass(frozen=True)
class CheckToolUseRequest:
    """One `PreToolUse` input with the Agent identity its launch put in the environment."""

    tool_name: str
    tool_input: dict[str, Any]
    session_id: str
    agent_id: str
    role: Role
    worktree: Path

    @classmethod
    def from_hook_input(cls, hook_input: dict[str, Any], environment: dict[str, str]) -> CheckToolUseRequest:
        tool_name = hook_input.get("tool_name")
        tool_input = hook_input.get("tool_input", {})
        session_id = hook_input.get("session_id")
        cwd = hook_input.get("cwd")
        if not isinstance(tool_name, str) or not tool_name:
            raise FactoryError(ErrorCode.INPUT_INVALID, "PreToolUse input has no tool_name")
        if not isinstance(tool_input, dict):
            raise FactoryError(ErrorCode.INPUT_INVALID, "PreToolUse tool_input is not an object")
        if not isinstance(session_id, str) or not session_id:
            raise FactoryError(ErrorCode.INPUT_INVALID, "PreToolUse input has no session_id")
        if not isinstance(cwd, str) or not cwd:
            raise FactoryError(ErrorCode.INPUT_INVALID, "PreToolUse input has no cwd")
        return cls(
            tool_name,
            tool_input,
            session_id,
            _environment_value(environment, "FACTORY_AGENT_ID"),
            _role(environment),
            Path(cwd),
        )

    @property
    def is_write(self) -> bool:
        return self.tool_name in WRITE_TOOLS

    @property
    def command(self) -> str:
        command = self.tool_input.get("command")
        return command if isinstance(command, str) else ""

    def paths(self) -> list[str]:
        """Every path a write tool names; a write tool that names none is a refusal, not a pass."""
        found = [self.tool_input[name] for name in PATH_FIELDS if isinstance(self.tool_input.get(name), str)]
        if not found:
            raise FactoryError(
                ErrorCode.INPUT_INVALID, f"PreToolUse {self.tool_name} input names no file path"
            )
        return found


def _environment_value(environment: dict[str, str], name: str) -> str:
    value = environment.get(name)
    if not value:
        raise FactoryError(ErrorCode.SESSION_NOT_FACTORY, f"{name} is not set for this hook")
    return value


def _role(environment: dict[str, str]) -> Role:
    value = _environment_value(environment, "FACTORY_ROLE")
    try:
        return Role(value)
    except ValueError:
        raise FactoryError(
            ErrorCode.SESSION_NOT_FACTORY, f"FACTORY_ROLE {value} is not a Factory Role"
        ) from None
