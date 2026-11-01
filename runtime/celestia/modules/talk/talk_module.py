from collections.abc import Callable
from typing import Any

from celestia.modules.talk.talk_controller import TalkController
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


def rpc_methods(controller: TalkController) -> dict[str, Callable[[Caller, dict[str, Any]], Response]]:
    return {
        "agent.channel.create": controller.agent_channel_create,
        "agent.channel.add-member": controller.agent_channel_add_member,
        "agent.channel.post": controller.agent_channel_post,
        "agent.inbox": controller.agent_inbox,
        "agent.contacts.set": controller.agent_contacts_set,
    }
