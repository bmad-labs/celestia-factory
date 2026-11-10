from celestia.modules.talk.commands.handlers.ensure_general_channel_handler import (
    EnsureGeneralChannelHandler,
)
from celestia.modules.talk.commands.handlers.ensure_interviews_channel_handler import (
    EnsureInterviewsChannelHandler,
)
from celestia.modules.talk.commands.handlers.ensure_lab_channel_handler import (
    EnsureLabChannelHandler,
)
from celestia.modules.talk.commands.handlers.seed_contacts_handler import SeedContactsHandler

COMMAND_HANDLERS = [
    EnsureGeneralChannelHandler,
    EnsureInterviewsChannelHandler,
    EnsureLabChannelHandler,
    SeedContactsHandler,
]
