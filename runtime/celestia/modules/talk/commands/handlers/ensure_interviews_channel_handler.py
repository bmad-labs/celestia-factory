from typing import ClassVar

from celestia.modules.talk.commands.ensure_interviews_channel_command import (
    EnsureInterviewsChannelCommand,
)
from celestia.modules.talk.usecases.ensure_interviews_channel_usecase import (
    EnsureInterviewsChannelUseCase,
)


class EnsureInterviewsChannelHandler:
    """The first start creates `interviews`; a later start returns its header id and writes nothing."""

    command_type: ClassVar[type[EnsureInterviewsChannelCommand]] = EnsureInterviewsChannelCommand

    def __init__(self, ensure_interviews_channel: EnsureInterviewsChannelUseCase) -> None:
        self._ensure_interviews_channel = ensure_interviews_channel

    def execute(self, command: EnsureInterviewsChannelCommand) -> None:
        self._ensure_interviews_channel.execute()
