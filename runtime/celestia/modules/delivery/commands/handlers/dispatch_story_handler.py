import logging
from typing import TYPE_CHECKING

from celestia.modules.delivery.commands.dispatch_story_command import DispatchStoryCommand
from celestia.modules.delivery.models.dispatch_held import DispatchHeld
from celestia.modules.delivery.models.presenters.dispatch_presenter import DispatchPresenter
from celestia.utils.factory_error import FactoryError

if TYPE_CHECKING:
    from celestia.modules.delivery.usecases.dispatch_story_usecase import DispatchStoryUseCase

logger = logging.getLogger(__name__)


class DispatchStoryHandler:
    """Starts a claimed Story's worktree and Dev Agent session (AD-1, AD-8).

    A Lab already held by another Story's live Dev answers a `DispatchPresenter` whose `refused` names the
    holder, so the runner parks the claim (D31). Every other refusal is logged and answers None (D2): the
    `run.state-changed` record of the claim is a fact the Delivery Manager can see, so answering an error
    for a move that happened would be a lie, and `ReconcileRunsUseCase` retries the dispatch.
    """

    command_type = DispatchStoryCommand

    def __init__(self, dispatch: DispatchStoryUseCase) -> None:
        self._dispatch = dispatch

    def execute(self, command: DispatchStoryCommand) -> DispatchPresenter | None:
        try:
            return self._dispatch.execute(command)
        except DispatchHeld as held:
            logger.warning(
                "%s: the dispatch was refused and the claim will be parked: %s",
                command.story_id,
                held.message,
            )
            return DispatchPresenter(command.story_id, False, refused=held.message)
        except (FactoryError, OSError) as error:
            logger.warning(
                "%s: the dispatch was refused and the next loop retries it: %s",
                command.story_id,
                getattr(error, "message", error),
            )
            return None
