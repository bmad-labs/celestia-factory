from celestia.modules.talk.usecases.add_channel_member_usecase import AddChannelMemberUseCase
from celestia.modules.talk.usecases.create_channel_usecase import CreateChannelUseCase
from celestia.modules.talk.usecases.ensure_general_channel_usecase import EnsureGeneralChannelUseCase
from celestia.modules.talk.usecases.post_inbox_item_usecase import PostInboxItemUseCase
from celestia.modules.talk.usecases.post_to_channel_usecase import PostToChannelUseCase
from celestia.modules.talk.usecases.read_inbox_usecase import ReadInboxUseCase

USE_CASES = [
    CreateChannelUseCase,
    AddChannelMemberUseCase,
    PostToChannelUseCase,
    EnsureGeneralChannelUseCase,
    ReadInboxUseCase,
    PostInboxItemUseCase,
]
