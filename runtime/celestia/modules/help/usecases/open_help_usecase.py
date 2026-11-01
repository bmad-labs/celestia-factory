import logging
from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.help.models.presenters.help_opened_presenter import HelpOpenedPresenter
from celestia.modules.help.models.requests.open_help_request import OpenHelpRequest
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.channel import members_of
from celestia.shared.domain.rules.help_ladder import (
    HELP_LOG,
    helpers_for,
    lab_general_channel,
    lab_partner,
    open_record,
    start_step,
    step_item,
    summary,
)
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.domain.rules.record_files import channel_file

logger = logging.getLogger(__name__)


class OpenHelpUseCase:
    """`agent.help-request.open`: one `help.opened` at the caller's start step, then one item per helper (FR-34).

    The request is written first and its items after it, and only then are the helpers rung: a wake never
    leads a record. A retry with the same request id finds the first request and rings nobody twice.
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

    def execute(self, request: OpenHelpRequest) -> HelpOpenedPresenter:
        step = start_step(request.agent_id)
        helpers = helpers_for(step, request.agent_id, self._lab_members(request.agent_id))
        if not helpers:
            # A Lab Channel that names no other Agent yet, or none at all: the Lab's other Agent asks.
            helpers = _partner(request.agent_id)
        opened = self._records.append(
            HELP_LOG,
            open_record(request.agent_id, step, helpers, request.fields(), self._now(), request.request_id),
        )
        newcomers = [helper for helper in helpers if self._append_item(request.agent_id, opened, helper)]
        for helper in newcomers:
            self._wake(helper)
        return HelpOpenedPresenter(opened.id, str(step), helpers)

    def _lab_members(self, agent_id: str) -> tuple[str, ...]:
        """The members of the Lab's `general` Channel; empty for a shared Agent or no Channel yet."""
        channel = lab_general_channel(agent_id)
        if channel is None:
            return ()
        return members_of(self._records.records(channel_file(channel)))

    def _append_item(self, requester: str, opened: Record, helper: str) -> bool:
        """Write the helper's item; True when this call wrote it, so a retry rings nobody twice."""
        line = summary(
            f"{requester} asks for help at step {opened.fields['step']}: {opened.fields['blocked']}"
        )
        item = step_item(requester, helper, opened.id, line, self._now())
        return self._records.append(inbox_log(helper), item).id == item.id

    def _wake(self, helper: str) -> None:
        """Ring one helper after its item is written; one failed wake never stops the others."""
        try:
            self._bus.execute(WakeAgentCommand(helper, "help"))
        except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
            logger.warning("%s: the Help Request wake failed: %r", helper, error)


def _partner(agent_id: str) -> tuple[str, ...]:
    partner = lab_partner(agent_id)
    return (partner,) if partner is not None else ()
