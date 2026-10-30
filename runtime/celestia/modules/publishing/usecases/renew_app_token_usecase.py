from celestia.modules.publishing.models.responses.publish_response import PublishResponse
from celestia.shared.domain.apis.app_token_api import AppTokenApi


class RenewAppTokenUseCase:
    """Timer `token` (55 min): mint a new installation token and write `secrets/app-token`."""

    def __init__(self, app_token: AppTokenApi) -> None:
        self._app_token = app_token

    def execute(self) -> PublishResponse:
        self._app_token.renew()
        return PublishResponse("token-renewed")
