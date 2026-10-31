from collections.abc import Callable
from datetime import UTC, datetime

from celestia.modules.observing.models.presenters.observe_presenter import ObservePresenter
from celestia.modules.observing.models.requests.record_alert_request import RecordAlertRequest
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.repositories.record_repository import RecordRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

ALERT_KIND = "guard.alert"
ALERT_LOG = "alerts.jsonl"


class RecordAlertUseCase:
    """`hook.alert`: append one `guard.alert` for a deny a hook reported (AD-9, D9).

    A record would create `gate/state/.factory/`, and a non-empty `gate/` stops the first `git clone`;
    so a state worktree that is not ready yet refuses the report (CF601) and the hook spools it.
    """

    def __init__(
        self,
        records: RecordRepository,
        state_ready: Callable[[], bool],
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._records = records
        self._state_ready = state_ready
        self._now = now

    def execute(self, request: RecordAlertRequest) -> ObservePresenter:
        if not self._state_ready():
            raise FactoryError(
                ErrorCode.RUNNER_UNAVAILABLE,
                "The Factory state worktree is not ready; the report waits in the spool",
            )
        record = Record.create(
            request.agent_id, ALERT_KIND, request.request_id, request.fields(), self._now()
        )
        appended = self._records.append(ALERT_LOG, record)
        return ObservePresenter.written(ALERT_KIND, appended.id)
