from celestia.modules.publishing.usecases.commit_state_usecase import CommitStateUseCase
from celestia.modules.publishing.usecases.prepare_state_usecase import PrepareStateUseCase
from celestia.modules.publishing.usecases.renew_app_token_usecase import RenewAppTokenUseCase


class PublishingController:
    """Timers `loop` and `token`."""

    def __init__(
        self,
        prepare_state: PrepareStateUseCase,
        commit_state: CommitStateUseCase,
        renew_app_token: RenewAppTokenUseCase,
    ) -> None:
        self._prepare_state = prepare_state
        self._commit_state = commit_state
        self._renew_app_token = renew_app_token

    def loop(self) -> None:
        # Preparing is a no-op once `gate/state/` exists, so a start that could not reach GitHub
        # is repaired by the next loop.
        self._prepare_state.execute()
        self._commit_state.execute()

    def token(self) -> None:
        self._renew_app_token.execute()
