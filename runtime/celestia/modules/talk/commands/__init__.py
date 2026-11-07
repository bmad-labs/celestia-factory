from celestia.modules.talk.commands.handlers.ensure_general_channel_handler import (
    EnsureGeneralChannelHandler,
)
from celestia.modules.talk.commands.handlers.ensure_interviews_channel_handler import (
    EnsureInterviewsChannelHandler,
)
from celestia.modules.talk.commands.handlers.ensure_lab_channel_handler import (
    EnsureLabChannelHandler,
)

COMMAND_HANDLERS = [EnsureGeneralChannelHandler, EnsureInterviewsChannelHandler, EnsureLabChannelHandler]
