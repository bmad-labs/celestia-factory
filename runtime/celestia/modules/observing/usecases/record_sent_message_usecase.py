import hashlib
import logging
import re
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from celestia.modules.observing.models.presenters.observe_presenter import ObservePresenter
from celestia.modules.observing.models.requests.record_sent_message_request import (
    RecordSentMessageRequest,
)
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.channel import MESSAGE, dm_channel
from celestia.shared.domain.rules.display_names import (
    SUBAGENT_ID,
    display_name_index,
    message_recipient,
    pid_of_socket,
)
from celestia.shared.domain.rules.inbox import ITEM, NOTICE, inbox_log, notice, summary
from celestia.shared.domain.rules.record_files import channel_file
from celestia.utils.factory_error import FactoryError

LABS_LOG = "labs.jsonl"
RUNNER = "runner"
# One open problem: a name that does not map is the same problem however often it happens.
UNNAMED_PROBLEM = "dm-recipient"
HEALTH_RECORD = "registry/health.json"
# The `requestId` shape `_common.schema.json` allows; another address is digested so a notice is never
# refused for an address an Agent typed verbatim. The digest is 32 hex: a 12-hex prefix collided on two
# real inputs (`"collision 10054453"` and `"collision 49390026"`), which would share one notice key.
REQUEST_ID_SAFE = re.compile(r"[A-Za-z0-9:._/-]+")
REQUEST_ID_LIMIT = 128
KEY_DIGEST = 32
# The item kind a receiver reads from `celestia inbox` for a direct message (D10, `inbox.item`).
MESSAGE_ITEM = "message"
TOPIC_LIMIT = 80
DEFAULT_TOPIC = "direct message"

logger = logging.getLogger(__name__)


class RecordSentMessageUseCase:
    """`hook.message-sent`: one `channel.message` and one inbox item for a delivered `SendMessage`.

    The sender is the caller the socket bound, never a field of the report. The receiver arrives as a
    display name, an `agent_id`, a `session_id` (whole or a unique prefix), or the session's inbox socket
    address. A value that maps to no Agent leaves no channel message, because a DM names two fixed ids, and
    opens one health problem plus one notice to the sender to resend by display name, so the next
    `celestia status` shows it instead of losing the message. A message to the sender's own subagent is
    delivered and is no talk between Agents, so it leaves nothing. The item points at the channel message and
    rings the same wake ladder as any other inbox item, so an idle receiver starts and a wedged one leaves
    a row the health digest can name. A Channel post goes through `PostToChannelUseCase` and keeps its own
    items.
    """

    def __init__(
        self,
        records: RecordRepository,
        config: ConfigRepository,
        health: HealthProblemRepository,
        registry: RegistryRepository,
        bus: CommandBus,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        new_request_id: Callable[[], str] = lambda: uuid.uuid4().hex,
    ) -> None:
        self._records = records
        self._config = config
        self._health = health
        self._registry = registry
        self._bus = bus
        self._now = now
        self._new_request_id = new_request_id

    def execute(self, request: RecordSentMessageRequest, sender: str) -> ObservePresenter:
        names = self._name_index()
        if names is None:
            return ObservePresenter.replayed(MESSAGE, [])
        receiver = message_recipient(request.to, names, self._registry.sessions())
        if receiver is None:
            if SUBAGENT_ID.fullmatch(request.to) is None:
                self._report_unnamed(sender, request)
            return ObservePresenter.replayed(MESSAGE, [])
        channel = dm_channel(sender, receiver)
        record = Record.create(
            RUNNER,
            MESSAGE,
            f"{RUNNER}:dm:{request.session_id}:{self._new_request_id()}",
            _fields(channel, sender, receiver, request.text),
            self._now(),
        )
        message = self._records.append(channel_file(channel), record)
        self._ring(receiver, message)
        return ObservePresenter.written(MESSAGE, message.id)

    def _ring(self, receiver: str, message: Record) -> None:
        """One item that points at the message, and one wake; a retry writes neither a second time."""
        item = Record.create(
            RUNNER,
            ITEM,
            f"{RUNNER}:dm-item:{message.id}:{receiver}",
            {
                "to": receiver,
                "item": MESSAGE_ITEM,
                "ref": message.id,
                "summary": summary(
                    f"Direct message from {message.fields['from']}: {message.fields['topic']}"
                ),
            },
            self._now(),
        )
        written = self._records.append(inbox_log(receiver), item)
        if written.id != item.id:
            return
        try:
            self._bus.execute(WakeAgentCommand(receiver, MESSAGE_ITEM))
        except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
            logger.warning("%s: the direct-message wake failed: %r", receiver, error)

    def _name_index(self) -> dict[str, str] | None:
        """The names of the active Term Set and the open Labs; None when the config does not load."""
        try:
            term_set = self._config.load().term_set
        except FactoryError as error:
            self._health.add(
                UNNAMED_PROBLEM,
                f"A direct message was not recorded: {error.message}",
                self._now(),
            )
            return None
        return display_name_index(term_set, self._records.records(LABS_LOG))

    def _report_unnamed(self, sender: str, request: RecordSentMessageRequest) -> None:
        addressed = request.to
        reason = (
            "no session in the registry has the pid that address names"
            if pid_of_socket(addressed) is not None
            else "no Agent has that display name"
        )
        self._health.add(
            UNNAMED_PROBLEM,
            f'{sender} messaged "{addressed}", but {reason}; the message is not recorded',
            self._now(),
        )
        self._ring_sender(sender, request)

    def _ring_sender(self, sender: str, request: RecordSentMessageRequest) -> None:
        """One notice to the sender of a lost message, and one wake; a retry writes neither again."""
        item = notice(
            sender,
            _notice_key(sender, request),
            HEALTH_RECORD,
            "the message was not delivered; resend by display name",
            self._now(),
            session_id=request.session_id,
        )
        written = self._records.append(inbox_log(sender), item)
        if written.id != item.id:
            return
        try:
            self._bus.execute(WakeAgentCommand(sender, NOTICE))
        except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
            logger.warning("%s: the dm-recipient notice wake failed: %r", sender, error)


def _notice_key(sender: str, request: RecordSentMessageRequest) -> str:
    """A stable request id for one lost address: the address when safe, else its digest (AD-5)."""
    head = f"runner:dm-recipient:{sender}:{request.session_id}:"
    if REQUEST_ID_SAFE.fullmatch(request.to) and len(head) + len(request.to) <= REQUEST_ID_LIMIT:
        return f"{head}{request.to}"
    return f"{head}{hashlib.sha256(request.to.encode('utf-8', 'surrogatepass')).hexdigest()[:KEY_DIGEST]}"


def _fields(channel: str, sender: str, receiver: str, text: str) -> dict[str, Any]:
    """The `P_CHANNEL_MESSAGE` fields of a DM; the hook reports no topic, so the text's first words are it."""
    return {
        "channel": channel,
        "from": sender,
        "to": [receiver],
        "topic": " ".join(text.split())[:TOPIC_LIMIT] or DEFAULT_TOPIC,
        "status": "open",
        "text": text,
        "via": "send-message",
    }
