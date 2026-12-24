from typing import ClassVar

from celestia.modules.sessions.commands.epic_restart_command import EpicRestartCommand
from celestia.modules.sessions.usecases.epic_restart_usecase import EpicRestartUseCase


class EpicRestartHandler:
    """Restart the two shared Roles that must not carry an Epic's context into the next one (FR-35)."""

    command_type: ClassVar[type[EpicRestartCommand]] = EpicRestartCommand

    def __init__(self, epic_restart: EpicRestartUseCase) -> None:
        self._epic_restart = epic_restart

    def execute(self, command: EpicRestartCommand) -> None:
        self._epic_restart.execute(command.work_unit)
