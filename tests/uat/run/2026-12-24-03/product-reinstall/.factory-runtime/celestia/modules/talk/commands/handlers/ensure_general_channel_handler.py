from typing import ClassVar

from celestia.modules.talk.commands.ensure_general_channel_command import EnsureGeneralChannelCommand
from celestia.modules.talk.usecases.ensure_general_channel_usecase import EnsureGeneralChannelUseCase


class EnsureGeneralChannelHandler:
    """The first start creates `general`; a later start returns its header id and writes nothing."""

    command_type: ClassVar[type[EnsureGeneralChannelCommand]] = EnsureGeneralChannelCommand

    def __init__(self, ensure_general_channel: EnsureGeneralChannelUseCase) -> None:
        self._ensure_general_channel = ensure_general_channel

    def execute(self, command: EnsureGeneralChannelCommand) -> None:
        self._ensure_general_channel.execute()
