from celestia.modules.talk.usecases.add_channel_member_usecase import AddChannelMemberUseCase
from celestia.modules.talk.usecases.create_channel_usecase import CreateChannelUseCase
from celestia.modules.talk.usecases.ensure_general_channel_usecase import EnsureGeneralChannelUseCase
from celestia.modules.talk.usecases.ensure_interviews_channel_usecase import (
    EnsureInterviewsChannelUseCase,
)
from celestia.modules.talk.usecases.post_inbox_item_usecase import PostInboxItemUseCase
from celestia.modules.talk.usecases.post_to_channel_usecase import PostToChannelUseCase
from celestia.modules.talk.usecases.read_inbox_usecase import ReadInboxUseCase
from celestia.modules.talk.usecases.seed_contacts_usecase import SeedContactsUseCase
from celestia.modules.talk.usecases.set_contacts_usecase import SetContactsUseCase

USE_CASES = [
    CreateChannelUseCase,
    AddChannelMemberUseCase,
    PostToChannelUseCase,
    EnsureGeneralChannelUseCase,
    EnsureInterviewsChannelUseCase,
    ReadInboxUseCase,
    PostInboxItemUseCase,
    SeedContactsUseCase,
    SetContactsUseCase,
]
