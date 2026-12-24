import logging
from collections.abc import Callable, Iterable
from datetime import UTC, datetime

from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.modules.talk.models.presenters.channel_post_presenter import ChannelPostPresenter
from celestia.modules.talk.models.requests.post_to_channel_request import PostToChannelRequest
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.channel import MESSAGE, header_of, members_of
from celestia.shared.domain.rules.inbox import ITEM, inbox_log
from celestia.shared.domain.rules.record_files import channel_file
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

MESSAGE_ITEM = "message"
SUMMARY_LIMIT = 200

logger = logging.getLogger(__name__)


class PostToChannelUseCase:
    """`agent.channel.post`: one message, one item per receiver, then one wake per receiver (FR-19, AD-3).

    The message is written first, then its items, and only then are the receivers rung: a wake never leads a
    record. Each item points at the message id and copies no text. A retry with the same request id finds the
    first message, and each item's id is derived from that message, so no item is duplicated either.
    """

    def __init__(
        self,
        records: RecordRepository,
        bus: CommandBus,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._records = records
        self._bus = bus
        self._now = now

    def execute(self, request: PostToChannelRequest) -> ChannelPostPresenter:
        path = channel_file(request.channel)
        records = self._records.records(path)
        if header_of(records) is None:
            raise FactoryError(
                ErrorCode.RECORD_UNKNOWN, f"No Channel named {request.channel}; create it first"
            )
        if request.agent_id not in members_of(records):
            raise FactoryError(
                ErrorCode.NOT_CHANNEL_MEMBER,
                f"You are not a member of {request.channel}; ask its owner to add you",
            )
        message = self._records.append(
            path,
            Record.create(request.agent_id, MESSAGE, request.request_id, request.fields(), self._now()),
        )
        delivered = _unique(request.to)
        newcomers = [receiver for receiver in delivered if self._append_item(request, message, receiver)]
        for receiver in newcomers:
            self._wake(receiver)
        return ChannelPostPresenter(message.id, delivered)

    def _append_item(self, request: PostToChannelRequest, message: Record, receiver: str) -> bool:
        """Write the receiver's item; True when this call wrote it, so a retry rings nobody twice."""
        item = self._item(request, message, receiver)
        return self._records.append(inbox_log(receiver), item).id == item.id

    def _item(self, request: PostToChannelRequest, message: Record, receiver: str) -> Record:
        """The item that tells `receiver` the message waits; its id ties the write to that one message."""
        fields = {
            "to": receiver,
            "item": MESSAGE_ITEM,
            "ref": message.id,
            "summary": _summary(request),
        }
        request_id = f"{request.agent_id}:channel-item:{message.id}:{receiver}"
        return Record.create(request.agent_id, ITEM, request_id, fields, self._now())

    def _wake(self, receiver: str) -> None:
        """Ring one receiver after its item is written; one failed wake never stops the others."""
        try:
            self._bus.execute(WakeAgentCommand(receiver, MESSAGE_ITEM))
        except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
            logger.warning("%s: the Channel wake failed: %r", receiver, error)


def _unique(members: Iterable[str]) -> tuple[str, ...]:
    """Receivers in the order given, each once: one item per receiver."""
    return tuple(dict.fromkeys(members))


def _summary(request: PostToChannelRequest) -> str:
    return f"New message in {request.channel} from {request.agent_id}: {request.topic}"[:SUMMARY_LIMIT]
