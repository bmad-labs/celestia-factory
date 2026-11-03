from typing import ClassVar

from celestia.modules.sessions.commands.stop_session_command import StopSessionCommand
from celestia.modules.sessions.usecases.stop_session_usecase import StopSessionUseCase


class StopSessionHandler:
    """End one session and keep the Factory running; a Lab destroy is the sender today (AD-1)."""

    command_type: ClassVar[type[StopSessionCommand]] = StopSessionCommand

    def __init__(self, stop_session: StopSessionUseCase) -> None:
        self._stop_session = stop_session

    def execute(self, command: StopSessionCommand) -> None:
        self._stop_session.execute(command.agent_id, command.end_reason)
