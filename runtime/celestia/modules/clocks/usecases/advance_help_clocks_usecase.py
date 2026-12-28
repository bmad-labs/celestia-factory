import logging
from datetime import datetime

from celestia.modules.clocks.models.requests.advance_help_clocks_request import (
    AdvanceHelpClocksRequest,
)
from celestia.modules.clocks.models.responses.clock_response import ClockResponse
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.apis.clock_api import ClockApi
from celestia.shared.domain.entities.help_request import HelpRequest
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.help_step import HelpStep
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.rules.help_ladder import (
    CANNOT_HELP,
    DELIVERY_MANAGER,
    HELP_LOG,
    RUNNER,
    TIMEOUT,
    WAIT_EXPIRED,
    helpers_for,
    moved_up_record,
    next_open_record,
    next_step,
    requests_from,
    step_item,
)
from celestia.shared.domain.rules.inbox import inbox_log, notice, summary

logger = logging.getLogger(__name__)


class AdvanceHelpClocksUseCase:
    """`loop`: every Help Request whose 5-minute step ran out moves up, in awake time (FR-34, AD-12).

    A request whose helper said that it cannot help moves up without a wait.

    The step clock starts when the request was written, or when its newest wait reply set the minutes.
    A sleep of the Mac is skipped, so a request never runs out while nobody could answer it. Each move
    writes `help.moved-up` and the next step, then rings the next helpers; a lost loop re-checks the
    same open requests.
    """

    def __init__(self, records: RecordRepository, bus: CommandBus, clock: ClockApi) -> None:
        self._records = records
        self._bus = bus
        self._clock = clock

    def execute(self, request: AdvanceHelpClocksRequest) -> ClockResponse:
        now = self._clock.now()
        woken: list[str] = []
        for help_request in requests_from(self._records.records(HELP_LOG)):
            if not help_request.is_open:
                continue
            if help_request.cannot_help:
                reason = CANNOT_HELP
            elif help_request.step_expired(self._clock.awake_since(help_request.deadline_base)):
                reason = WAIT_EXPIRED if help_request.wait_reply is not None else TIMEOUT
            else:
                continue
            if help_request.step is HelpStep.HIGHER:
                # FR-16: from `higher` the Delivery Manager takes it to the User, never another step.
                woken.extend(self._escalate(help_request, reason, now))
                continue
            step = next_step(help_request.step)
            helpers = helpers_for(step, help_request.requester)
            opened = next_open_record(help_request, step, helpers, now)
            self._records.append(
                HELP_LOG,
                moved_up_record(
                    help_request,
                    reason,
                    RUNNER,
                    opened.id,
                    now,
                    f"{RUNNER}:help-move:{help_request.id}",
                ),
            )
            self._records.append(HELP_LOG, opened)
            woken.extend(self._ring(opened, helpers, now))
        return ClockResponse(tuple(woken))

    def _escalate(self, help_request: HelpRequest, reason: str, now: datetime) -> list[str]:
        """Close the `higher` step with no next one, then tell the Delivery Manager to open an Escalation."""
        self._records.append(
            HELP_LOG,
            moved_up_record(
                help_request,
                reason,
                RUNNER,
                None,
                now,
                f"{RUNNER}:help-move:{help_request.id}",
            ),
        )
        line = summary(
            f"A Help Request got no answer at step higher: ask the User as one Escalation ({help_request.blocked})"
        )
        item = notice(
            DELIVERY_MANAGER,
            f"{RUNNER}:help-escalation:{help_request.id}",
            help_request.id,
            line,
            now,
        )
        written = self._records.append(inbox_log(DELIVERY_MANAGER), item)
        if written.id != item.id:
            return []
        return [DELIVERY_MANAGER] if self._wake(DELIVERY_MANAGER) else []

    def _ring(self, opened: Record, helpers: tuple[str, ...], now: datetime) -> list[str]:
        """One item per next-step helper, then one wake each; a failed wake leaves the item for the tick."""
        line = summary(f"A Help Request moved up to step {opened.fields['step']} and waits for you")
        woken = []
        for helper in helpers:
            item = step_item(RUNNER, helper, opened.id, line, now)
            written = self._records.append(inbox_log(helper), item)
            if written.id != item.id:
                continue
            try:
                self._bus.execute(WakeAgentCommand(helper, "help"))
            except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
                logger.warning("%s: the Help clock wake failed: %r", helper, error)
                continue
            woken.append(helper)
        return woken

    def _wake(self, agent_id: str) -> bool:
        """Ring one Agent after its item is written; a failed wake leaves the item for the tick."""
        try:
            self._bus.execute(WakeAgentCommand(agent_id, "notice"))
        except Exception as error:  # noqa: BLE001 -- the item is written; the tick rings again (D16)
            logger.warning("%s: the Escalation notice wake failed: %r", agent_id, error)
            return False
        return True
