import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

from celestia.modules.observing.models.presenters.observe_presenter import ObservePresenter
from celestia.modules.observing.models.requests.record_sent_message_request import (
    RecordSentMessageRequest,
)
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.repositories.health_problem_repository import HealthProblemRepository
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.channel import MESSAGE, dm_channel
from celestia.shared.domain.rules.display_names import display_name_index, pid_of_socket
from celestia.shared.domain.rules.record_files import channel_file
from celestia.utils.factory_error import FactoryError

LABS_LOG = "labs.jsonl"
RUNNER = "runner"
# One open problem: a name that does not map is the same problem however often it happens.
UNNAMED_PROBLEM = "dm-recipient"
TOPIC_LIMIT = 80
DEFAULT_TOPIC = "direct message"


class RecordSentMessageUseCase:
    """`hook.message-sent`: one `channel.message` for a delivered `SendMessage` (FR-19, AD-3).

    The sender is the caller the socket bound, never a field of the report. The receiver arrives as a
    display name or as the session's inbox socket address. A value that maps to no Agent leaves no
    record, because a DM names two fixed ids, and opens one health problem so the next `celestia status`
    shows it instead of losing the message.
    """

    def __init__(
        self,
        records: RecordRepository,
        config: ConfigRepository,
        health: HealthProblemRepository,
        registry: RegistryRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        new_request_id: Callable[[], str] = lambda: uuid.uuid4().hex,
    ) -> None:
        self._records = records
        self._config = config
        self._health = health
        self._registry = registry
        self._now = now
        self._new_request_id = new_request_id

    def execute(self, request: RecordSentMessageRequest, sender: str) -> ObservePresenter:
        names = self._name_index()
        if names is None:
            return ObservePresenter.replayed(MESSAGE, [])
        receiver = names.get(request.to) or self._session_agent(request.to)
        if receiver is None:
            self._report_unnamed(sender, request.to)
            return ObservePresenter.replayed(MESSAGE, [])
        channel = dm_channel(sender, receiver)
        record = Record.create(
            RUNNER,
            MESSAGE,
            f"{RUNNER}:dm:{request.session_id}:{self._new_request_id()}",
            _fields(channel, sender, receiver, request.text),
            self._now(),
        )
        return ObservePresenter.written(MESSAGE, self._records.append(channel_file(channel), record).id)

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

    def _session_agent(self, address: str) -> str | None:
        """The fixed id of the session a `uds:…/<pid>.sock` address names; None for a name or an unknown pid."""
        pid = pid_of_socket(address)
        if pid is None:
            return None
        return next(
            (session.agent_id for session in self._registry.sessions() if session.pid == pid),
            None,
        )

    def _report_unnamed(self, sender: str, addressed: str) -> None:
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
