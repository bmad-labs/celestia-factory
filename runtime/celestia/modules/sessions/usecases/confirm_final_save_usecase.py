import logging
from collections.abc import Callable
from dataclasses import replace
from datetime import UTC, datetime

from celestia.modules.sessions.models.presenters.final_save_presenter import FinalSavePresenter
from celestia.modules.sessions.models.requests.confirm_final_save_request import (
    ConfirmFinalSaveRequest,
)
from celestia.shared.domain.entities.shutdown import ShutdownPhase
from celestia.shared.domain.repositories.stop_repository import StopRepository

logger = logging.getLogger(__name__)


class ConfirmFinalSaveUseCase:
    """`agent.final-save` (`celestia final-save`): mark the caller's stop step done, so SIGTERM comes at once.

    A call outside a stop is acknowledged too: an Agent may report its final save at another session end
    (an Epic restart). Nothing is recorded, so a repeat writes nothing (AD-1).
    """

    def __init__(self, stop: StopRepository, now: Callable[[], datetime] = lambda: datetime.now(UTC)) -> None:
        self._stop = stop
        self._now = now

    def execute(self, request: ConfirmFinalSaveRequest) -> FinalSavePresenter:
        shutdown = self._stop.read()
        if shutdown is not None and shutdown.stopping:
            step = shutdown.session(request.agent_id)
            if step is not None and step.phase is ShutdownPhase.NOTICE and step.final_save_at is None:
                self._stop.save(shutdown.with_session(replace(step, final_save_at=self._now())))
                logger.info("%s: the final save is written", request.agent_id)
        return FinalSavePresenter()
