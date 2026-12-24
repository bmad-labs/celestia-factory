from collections.abc import Callable
from typing import Any

from celestia.shared.common.models.seedwork.command import Command


class CommandBus:
    """In-process commands: one handler per command type, run in the caller's thread."""

    def __init__(self) -> None:
        self._handlers: dict[type[Command], Callable[[Any], Any]] = {}

    def register[C: Command](self, command_type: type[C], handler: Callable[[C], Any]) -> None:
        if command_type in self._handlers:
            raise ValueError(f"{command_type.__name__} already has a handler")
        self._handlers[command_type] = handler

    def execute(self, command: Command) -> Any:
        """Run the handler of the command's type and return what it returns; its errors pass through."""
        handler = self._handlers.get(type(command))
        if handler is None:
            raise LookupError(f"{type(command).__name__} has no handler")
        return handler(command)
