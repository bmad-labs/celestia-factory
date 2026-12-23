from typing import Any

from celestia.modules.talk.models.requests.add_channel_member_request import AddChannelMemberRequest
from celestia.modules.talk.models.requests.create_channel_request import CreateChannelRequest
from celestia.modules.talk.models.requests.post_to_channel_request import PostToChannelRequest
from celestia.modules.talk.models.requests.read_inbox_request import ReadInboxRequest
from celestia.modules.talk.models.requests.set_contacts_request import SetContactsRequest
from celestia.modules.talk.usecases.add_channel_member_usecase import AddChannelMemberUseCase
from celestia.modules.talk.usecases.create_channel_usecase import CreateChannelUseCase
from celestia.modules.talk.usecases.post_to_channel_usecase import PostToChannelUseCase
from celestia.modules.talk.usecases.read_inbox_usecase import ReadInboxUseCase
from celestia.modules.talk.usecases.set_contacts_usecase import SetContactsUseCase
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, ProductLayout
from celestia.utils.response import Response


class TalkController:
    """JSON-RPC `agent.channel.create`, `agent.channel.add-member`, `agent.channel.post`,
    `agent.inbox` and `agent.contacts.set`; every Role calls the Channel commands (modules.md)."""

    def __init__(
        self,
        create_channel: CreateChannelUseCase,
        add_channel_member: AddChannelMemberUseCase,
        post_to_channel: PostToChannelUseCase,
        read_inbox: ReadInboxUseCase,
        set_contacts: SetContactsUseCase,
        layout: ProductLayout = DEFAULT_LAYOUT,
    ) -> None:
        self._holdouts = layout.holdouts_folder
        self._create_channel = create_channel
        self._add_channel_member = add_channel_member
        self._post_to_channel = post_to_channel
        self._read_inbox = read_inbox
        self._set_contacts = set_contacts

    def agent_channel_create(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._create_channel.execute(CreateChannelRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def agent_channel_add_member(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._add_channel_member.execute(AddChannelMemberRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())

    def agent_channel_post(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._post_to_channel.execute(
            PostToChannelRequest.from_params(params, caller, self._holdouts)
        )
        return Response.ok(presenter.message, presenter.to_data())

    def agent_inbox(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._read_inbox.execute(ReadInboxRequest.of(caller))
        return Response.ok(presenter.message, presenter.to_data())

    def agent_contacts_set(self, caller: Caller, params: dict[str, Any]) -> Response:
        presenter = self._set_contacts.execute(SetContactsRequest.from_params(params, caller))
        return Response.ok(presenter.message, presenter.to_data())
