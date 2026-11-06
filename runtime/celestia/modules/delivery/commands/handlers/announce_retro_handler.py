from typing import TYPE_CHECKING

from celestia.modules.delivery.commands.announce_retro_command import AnnounceRetroCommand

if TYPE_CHECKING:
    from celestia.modules.delivery.usecases.announce_retro_usecase import AnnounceRetroUseCase


class AnnounceRetroHandler:
    """Ring the Delivery Manager when a Story ends its work unit (Story 6.3, FR-31)."""

    command_type = AnnounceRetroCommand

    def __init__(self, announce: AnnounceRetroUseCase) -> None:
        self._announce = announce

    def execute(self, command: AnnounceRetroCommand) -> None:
        self._announce.execute(command)
