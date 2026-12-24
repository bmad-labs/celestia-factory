import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime

from celestia.modules.observing.models.presenters.observe_presenter import ObservePresenter
from celestia.modules.observing.models.requests.record_alert_request import RecordAlertRequest
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.constants.alerts import RULE_HOLDOUT_READ
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.shared.domain.repositories.registry_repository import RegistryRepository
from celestia.shared.domain.rules.holdout_path import alert_names_holdout
from celestia.shared.domain.rules.inbox import ITEM, NOTICE, RUNNER, inbox_log, summary
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, ProductLayout
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

ALERT_KIND = "guard.alert"
ALERT_LOG = "alerts.jsonl"

logger = logging.getLogger(__name__)


class RecordAlertUseCase:
    """`hook.alert`: append one `guard.alert` for a deny a hook reported (AD-9, D9).

    A record would create `gate/state/.factory/`, and a non-empty `gate/` stops the first `git clone`;
    so a state worktree that is not ready yet refuses the report (CF601) and the hook spools it.

    A holdout alert that names the folder flags the session in the registry, so no Role but the App
    Validator resumes its transcript, and wakes the Delivery Manager (AD-10). A spooled alert is
    replayed without that flag: the spool has no caller binding, so the live hook path owns the flag.
    """

    def __init__(
        self,
        records: RecordRepository,
        state_ready: Callable[[], bool],
        bus: CommandBus,
        registry: RegistryRepository,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        layout: ProductLayout = DEFAULT_LAYOUT,
    ) -> None:
        self._records = records
        self._holdouts = layout.holdouts_folder
        self._state_ready = state_ready
        self._bus = bus
        self._registry = registry
        self._now = now

    def execute(self, request: RecordAlertRequest, bound: bool = True) -> ObservePresenter:
        """Append the alert; `bound` is False for a replayed report whose caller the socket did not bind."""
        if not self._state_ready():
            raise FactoryError(
                ErrorCode.RUNNER_UNAVAILABLE,
                "The Factory state worktree is not ready; the report waits in the spool",
            )
        record = Record.create(
            request.agent_id, ALERT_KIND, request.request_id, request.fields(), self._now()
        )
        appended = self._records.append(ALERT_LOG, record)
        if request.rule == RULE_HOLDOUT_READ:
            if bound and alert_names_holdout(request.tool, request.target, self._holdouts):
                self._mark_holdout_read(request.session_id)
            self._notice_delivery_manager(request, appended.id)
            self._wake_delivery_manager()
        return ObservePresenter.written(ALERT_KIND, appended.id)

    def _mark_holdout_read(self, session_id: str) -> None:
        """The transcript holds holdout text now, whatever a later resume of it would show."""
        try:
            for session in self._registry.sessions():
                if session.session_id == session_id and not session.holdout_read:
                    self._registry.save(replace(session, holdout_read=True))
                    return
        except (FactoryError, OSError) as error:
            # The alert record stands; a session that keeps no flag still loses the transcript at the
            # next launch only if the flag is there, so the next report writes it.
            logger.warning("the holdout flag of session %s was not saved: %r", session_id, error)

    def _notice_delivery_manager(self, request: RecordAlertRequest, alert_id: str) -> None:
        """One `notice` points at the alert and names the rule and its tool, never the target (D10).

        A `Grep` or `Glob` target is an Agent-authored pattern, so it can hold any text, a holdout name
        included; the inbox carries no such text.
        """
        item = Record.create(
            RUNNER,
            ITEM,
            f"runner:{ALERT_KIND}:{alert_id}",
            {
                "to": str(Role.DELIVERY_MANAGER),
                "item": NOTICE,
                "ref": alert_id,
                "summary": summary(f"{request.rule}: {request.tool}"),
            },
            self._now(),
        )
        try:
            self._records.append(inbox_log(str(Role.DELIVERY_MANAGER)), item)
        except (FactoryError, OSError) as error:
            # The alert record stands; the wake still rings for the alert's own item.
            logger.warning("the holdout alert wrote no Delivery Manager item: %r", error)

    def _wake_delivery_manager(self) -> None:
        """The DM decides what to do with a session that read the hidden checks."""
        try:
            self._bus.execute(WakeAgentCommand(str(Role.DELIVERY_MANAGER), "notice"))
        except (FactoryError, OSError) as error:
            logger.warning("the holdout alert did not wake the Delivery Manager: %r", error)
