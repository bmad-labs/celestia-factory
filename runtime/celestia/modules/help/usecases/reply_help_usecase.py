import logging
from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.help.models.presenters.help_replied_presenter import HelpRepliedPresenter
from celestia.modules.help.models.requests.reply_help_request import ReplyHelpRequest
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.help_status import HelpStatus
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.help_ladder import (
    CANNOT_HELP,
    HELP_LOG,
    REPLIED,
    WAIT,
    may_answer,
    reply_item,
    request_of,
)
from celestia.shared.domain.rules.inbox import inbox_log, summary
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)


class ReplyHelpUseCase:
    """`agent.help-request.reply`: a helper answers, or says how many more minutes it needs (FR-34).

    An answer closes the step as `answered`, and a wait reply leaves it open and restarts its clock at N
    minutes. A `cannot-help` reply moves the request up at once: `move_up` runs the step clock, which moves
    it. The next loop does the same when that call fails. At step `higher` more than one Agent may answer, so
    each may still answer after another one closed the step; only a second answer by the same helper is refused. Either way the requester gets one `help-reply` item and one wake, after the
    reply is written.
    """

    def __init__(
        self,
        records: RecordRepository,
        bus: CommandBus,
        move_up: Callable[[], object],
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._records = records
        self._bus = bus
        self._move_up = move_up
        self._now = now

    def execute(self, request: ReplyHelpRequest) -> HelpRepliedPresenter:
        records = self._records.records(HELP_LOG)
        reply = Record.create(request.agent_id, REPLIED, request.request_id, request.fields(), self._now())
        earlier = self._records.find_by_request_id(HELP_LOG, request.request_id)
        if earlier is not None:
            # A retry of a call that landed: its first answer again, whether the request is still open.
            if not earlier.same_content(reply):
                raise FactoryError(
                    ErrorCode.REQUEST_ID_REUSED,
                    f"{HELP_LOG}: request id {request.request_id} was used with different input",
                )
            return HelpRepliedPresenter(earlier.id)
        help_request = request_of(records, request.help_id)
        if help_request is None:
            raise FactoryError(ErrorCode.RECORD_UNKNOWN, f"No Help Request {request.help_id}")
        if not may_answer(help_request, request.agent_id):
            raise FactoryError(
                ErrorCode.ROLE_NOT_ALLOWED,
                f"You are not a helper of step {help_request.step}; the requester's helper answers it",
            )
        if help_request.status is HelpStatus.MOVED_UP or help_request.answered_by(request.agent_id):
            raise FactoryError(
                ErrorCode.STATE_MOVE_INVALID,
                f"Help Request {request.help_id} is {help_request.status}; nothing waits for a reply",
            )
        written = self._records.append(HELP_LOG, reply)
        self._deliver(request, help_request.requester, written)
        if request.reply == CANNOT_HELP:
            self._advance(request.help_id)
        return HelpRepliedPresenter(written.id)

    def _advance(self, help_id: str) -> None:
        try:
            self._move_up()
        except Exception as error:  # noqa: BLE001 -- the reply is written; the next loop moves the request
            logger.warning("Help Request %s did not move up yet: %r", help_id, error)

    def _deliver(self, request: ReplyHelpRequest, requester: str, reply: Record) -> None:
        """Write the requester's item, then ring it once; a failed wake leaves the item for the tick."""
        item = reply_item(
            request.agent_id,
            requester,
            request.help_id,
            reply.id,
            summary(_summary(request)),
            self._now(),
        )
        written = self._records.append(inbox_log(requester), item)
        if written.id != item.id:
            return
        try:
            self._bus.execute(WakeAgentCommand(requester, "help-reply"))
        except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
            logger.warning("%s: the Help reply wake failed: %r", requester, error)


def _summary(request: ReplyHelpRequest) -> str:
    if request.reply == WAIT:
        return f"{request.agent_id} needs {request.wait_minutes} more minutes: {request.text}"
    if request.reply == CANNOT_HELP:
        return f"{request.agent_id} cannot help; your Help Request moved up: {request.text}"
    return f"{request.agent_id} answered your Help Request: {request.text}"
