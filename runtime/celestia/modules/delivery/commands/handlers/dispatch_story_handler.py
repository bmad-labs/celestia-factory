import logging
from typing import TYPE_CHECKING

from celestia.modules.delivery.commands.dispatch_story_command import DispatchStoryCommand
from celestia.modules.delivery.models.presenters.dispatch_presenter import DispatchPresenter
from celestia.shared.common.utils.dispatch_refusals import DispatchRefusals
from celestia.utils.factory_error import FactoryError

if TYPE_CHECKING:
    from celestia.modules.delivery.usecases.dispatch_story_usecase import DispatchStoryUseCase

logger = logging.getLogger(__name__)


class DispatchStoryHandler:
    """Starts a claimed Story's worktree and Dev Agent session (AD-1, AD-8).

    A refusal is logged and never raised (D2): the `run.state-changed` record of the claim is a fact the
    Delivery Manager can see, so answering an error for a move that happened would be a lie. None is the
    answer for a refused dispatch, so the caller that retries (`ReconcileRunsUseCase`) never counts it as
    dispatched; the claim record stands and the next loop retries the dispatch.
    """

    command_type = DispatchStoryCommand

    def __init__(self, dispatch: DispatchStoryUseCase, refusals: DispatchRefusals) -> None:
        self._dispatch = dispatch
        self._refusals = refusals

    def execute(self, command: DispatchStoryCommand) -> DispatchPresenter | None:
        try:
            answer = self._dispatch.execute(command)
        except (FactoryError, OSError) as error:
            self._refusals.refused(command.story_id)
            logger.warning(
                "%s: the dispatch was refused and the next loop retries it: %s",
                command.story_id,
                getattr(error, "message", error),
            )
            return None
        if answer is None or not answer.dispatched:
            self._refusals.refused(command.story_id)
            return answer
        self._refusals.dispatched(command.story_id)
        return answer
