import logging
from typing import Any

from celestia.modules.observing.models.presenters.observe_presenter import ObservePresenter
from celestia.modules.observing.models.requests.record_alert_request import RecordAlertRequest
from celestia.modules.observing.usecases.record_alert_usecase import ALERT_KIND, RecordAlertUseCase
from celestia.shared.domain.apis.spool_api import SpoolApi
from celestia.utils.factory_error import FactoryError

ALERT_METHOD = "hook.alert"

logger = logging.getLogger(__name__)


class DrainSpoolUseCase:
    """Replay `spool/hooks.jsonl` through the use cases above, then keep only what arrived meanwhile (D13).

    A report this runner cannot record goes back into the spool, so the next drain retries it; its
    request id makes a report that did record twice one record (CF104).
    """

    def __init__(self, spool: SpoolApi, record_alert: RecordAlertUseCase) -> None:
        self._spool = spool
        self._record_alert = record_alert

    def execute(self) -> ObservePresenter:
        ids = []
        for report in self._spool.drain():
            if report.get("method") != ALERT_METHOD:
                # Keeping it would replay an unknown line on every start; the method's own story owns it.
                logger.warning("dropped a spooled report of an unknown method: %r", report.get("method"))
                continue
            record_id = self._replay(report)
            if record_id is None:
                self._keep(report)
            else:
                ids.append(record_id)
        return ObservePresenter.replayed(ALERT_KIND, ids)

    def _keep(self, report: dict[str, Any]) -> None:
        """Put a report back for the next drain; a spool that refuses the line loses it, not the others."""
        try:
            self._spool.append(report)
        except (FactoryError, OSError) as error:
            logger.warning("a spooled report could not go back and is lost: %r", error)

    def _replay(self, report: dict[str, Any]) -> str | None:
        params = report.get("params")
        try:
            return self._record_alert.execute(
                RecordAlertRequest.from_params(params if isinstance(params, dict) else {})
            ).ids[0]
        except (FactoryError, OSError) as error:
            logger.warning("a spooled alert stays for the next drain: %s", error)
            return None
