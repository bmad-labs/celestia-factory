import logging
from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.help.models.presenters.help_moved_presenter import HelpMovedPresenter
from celestia.modules.help.models.requests.move_up_help_request import MoveHelpUpRequest
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.help_ladder import (
    CANNOT_HELP,
    HELP_LOG,
    MOVED_UP,
    helpers_for,
    moved_up_record,
    next_open_record,
    next_step,
    request_of,
    step_item,
    summary,
)
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)


class MoveHelpUpUseCase:
    """`agent.help-request.move-up`: the requester closes its step now and opens the next one (FR-34, D8).

    The `help.moved-up` line is written first, then the next step's `help.opened` with `parent_id` pointing
    at the first request of the ladder. Its helpers get an item and a wake only after both records are in.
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

    def execute(self, request: MoveHelpUpRequest) -> HelpMovedPresenter:
        records = self._records.records(HELP_LOG)
        earlier = self._records.find_by_request_id(HELP_LOG, request.request_id)
        if earlier is not None:
            # A retry of a move that landed: its first answer again, though the request is closed now.
            return self._answer_again(records, earlier, request)
        help_request = request_of(records, request.help_id)
        if help_request is None:
            raise FactoryError(ErrorCode.RECORD_UNKNOWN, f"No Help Request {request.help_id}")
        if help_request.requester != request.agent_id:
            raise FactoryError(ErrorCode.NOT_OWNER, f"Help Request {request.help_id} is not yours to move up")
        if not help_request.is_open:
            raise FactoryError(
                ErrorCode.STATE_MOVE_INVALID,
                f"Help Request {request.help_id} is {help_request.status}; it cannot move up",
            )
        now = self._now()
        step = next_step(help_request.step)
        helpers = helpers_for(step, help_request.requester)
        opened = next_open_record(help_request, step, helpers, now)
        self._records.append(
            HELP_LOG,
            moved_up_record(help_request, CANNOT_HELP, request.agent_id, opened.id, now, request.request_id),
        )
        self._records.append(HELP_LOG, opened)
        self._ring(request.agent_id, opened, helpers)
        return HelpMovedPresenter(str(step), opened.id)

    def _answer_again(
        self, records: list[Record], earlier: Record, request: MoveHelpUpRequest
    ) -> HelpMovedPresenter:
        """The first answer of a move, from its own line; a changed request is `CF104`."""
        closed = request_of(records, request.help_id)
        next_help_id = earlier.fields.get("next_help_id")
        if (
            earlier.kind != MOVED_UP
            or earlier.agent != request.agent_id
            or earlier.fields.get("help_id") != request.help_id
            or closed is None
            or not isinstance(next_help_id, str)
        ):
            raise FactoryError(
                ErrorCode.REQUEST_ID_REUSED,
                f"{HELP_LOG}: request id {request.request_id} was used with different input",
            )
        return HelpMovedPresenter(str(next_step(closed.step)), next_help_id)

    def _ring(self, writer: str, opened: Record, helpers: tuple[str, ...]) -> None:
        """One item per helper, then one wake each; a failed wake leaves the item for the tick."""
        line = summary(f"A Help Request moved up to step {opened.fields['step']} and waits for you")
        for helper in helpers:
            item = step_item(writer, helper, opened.id, line, self._now())
            written = self._records.append(inbox_log(helper), item)
            if written.id != item.id:
                continue
            try:
                self._bus.execute(WakeAgentCommand(helper, "help"))
            except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
                logger.warning("%s: the Help move wake failed: %r", helper, error)
