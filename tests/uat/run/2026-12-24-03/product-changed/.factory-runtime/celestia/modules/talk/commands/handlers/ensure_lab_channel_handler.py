from typing import ClassVar

from celestia.modules.talk.commands.ensure_lab_channel_command import EnsureLabChannelCommand
from celestia.modules.talk.usecases.ensure_lab_channel_usecase import EnsureLabChannelUseCase


class EnsureLabChannelHandler:
    """A Lab create writes `lab-<n>-general`; a retried create finds its header and writes nothing."""

    command_type: ClassVar[type[EnsureLabChannelCommand]] = EnsureLabChannelCommand

    def __init__(self, ensure_lab_channel: EnsureLabChannelUseCase) -> None:
        self._ensure_lab_channel = ensure_lab_channel

    def execute(self, command: EnsureLabChannelCommand) -> None:
        self._ensure_lab_channel.execute(command.lab_id)
