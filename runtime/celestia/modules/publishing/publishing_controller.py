import logging

from celestia.modules.publishing.usecases.commit_state_usecase import CommitStateUseCase
from celestia.modules.publishing.usecases.prepare_state_usecase import PrepareStateUseCase
from celestia.modules.publishing.usecases.publish_wiki_usecase import PublishWikiUseCase
from celestia.modules.publishing.usecases.renew_app_token_usecase import RenewAppTokenUseCase
from celestia.modules.publishing.usecases.sync_board_usecase import SyncBoardUseCase

logger = logging.getLogger(__name__)


class PublishingController:
    """Timers `loop` and `token`."""

    def __init__(
        self,
        prepare_state: PrepareStateUseCase,
        publish_wiki: PublishWikiUseCase,
        sync_board: SyncBoardUseCase,
        commit_state: CommitStateUseCase,
        renew_app_token: RenewAppTokenUseCase,
    ) -> None:
        self._prepare_state = prepare_state
        self._publish_wiki = publish_wiki
        self._sync_board = sync_board
        self._commit_state = commit_state
        self._renew_app_token = renew_app_token

    def loop(self) -> None:
        # Preparing is a no-op once `gate/state/` exists, so a start that could not reach GitHub
        # is repaired by the next loop. The Wiki publishes before the daily review's own loop entry
        # (AD-4), and the board writes before the commit, so its cache lands in it.
        self._prepare_state.execute()
        # A refused publish or board sync, such as a Wiki PR GitHub cannot merge, must not stop the
        # state commit of every later loop. The failure still reaches the timer after it.
        failures: list[Exception] = []
        for step in (self._publish_wiki, self._sync_board):
            try:
                step.execute()
            except Exception as error:  # noqa: BLE001 -- raised again after the commit
                logger.error("a `loop` step of `publishing` failed; the state commit still runs: %s", error)
                failures.append(error)
        self._commit_state.execute()
        if failures:
            raise failures[0]

    def token(self) -> None:
        self._renew_app_token.execute()
