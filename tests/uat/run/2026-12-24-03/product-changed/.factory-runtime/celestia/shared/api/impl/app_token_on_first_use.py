from collections.abc import Callable

from celestia.shared.domain.apis.app_token_api import AppTokenApi
from celestia.shared.domain.entities.config import Config
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.types.app_identity import AppIdentity


class AppTokenOnFirstUse:
    """The App token API, built from the config when first used and again when the App ids change.

    A runner started before the User filled `factory.toml` can then start the Factory once the User
    fills it, with no runner restart. Each call reads the config, so a config made invalid later
    refuses the call with its `CF604` or `CF608`.
    """

    def __init__(self, config: ConfigRepository, build: Callable[[Config], AppTokenApi]) -> None:
        self._config = config
        self._build = build
        self._built: AppTokenApi | None = None
        self._built_for: tuple[int, int] | None = None

    def _api(self) -> AppTokenApi:
        config = self._config.load()
        app = (config.factory.github_app_id, config.factory.github_installation_id)
        if self._built is None or app != self._built_for:
            self._built = self._build(config)
            self._built_for = app
        return self._built

    def current(self) -> str:
        return self._api().current()

    def renew(self) -> str:
        return self._api().renew()

    def identity(self) -> AppIdentity:
        return self._api().identity()
