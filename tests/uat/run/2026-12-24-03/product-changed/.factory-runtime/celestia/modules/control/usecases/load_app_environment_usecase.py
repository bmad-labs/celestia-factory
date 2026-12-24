from celestia.shared.domain.apis.keychain_api import KeychainApi
from celestia.shared.domain.repositories.app_env_repository import AppEnvRepository
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.rules.app_environment import is_env_name
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class LoadAppEnvironmentUseCase:
    """`control.start`: write the app secrets into `secrets/app.env` (AD-22, D8).

    Each `app_env_keys` entry is both the variable's name and the keychain item's account, and the item's
    service is `celestia.<repo>.app-env` (`macos-host.md`), so one list names every secret and scopes it
    to this repo. The earlier file is removed before the items are read: a missing one refuses the start
    with `CF604` naming it and leaves no secret for the Validator to source. An empty list clears the
    file, so a removed key leaves no stale value behind.
    """

    def __init__(
        self,
        config: ConfigRepository,
        keychain: KeychainApi,
        app_env: AppEnvRepository,
        repo_slug: str,
    ) -> None:
        self._config = config
        self._keychain = keychain
        self._app_env = app_env
        self._service = f"celestia.{repo_slug}.app-env"

    def execute(self) -> None:
        keys = self._config.load().factory.app_env_keys
        if not keys:
            self._app_env.clear()
            return
        self._check_names(keys)
        # Clear first: a key read that refuses must not leave the previous start's secrets for the
        # Validator to source.
        self._app_env.clear()
        self._app_env.write({key: self._read(key) for key in keys})

    def _check_names(self, keys: tuple[str, ...]) -> None:
        """A name that is not `[A-Z_][A-Z0-9_]*` would break the `source`, or run code in it (AD-22)."""
        for key in keys:
            if not is_env_name(key):
                raise FactoryError(
                    ErrorCode.CONFIG_INVALID,
                    f"app_env_keys: {key!r} is not a shell variable name; use upper-case letters, digits "
                    "and `_`, and do not start with a digit",
                )

    def _read(self, key: str) -> str:
        value = self._keychain.read(self._service, key)
        if value is None:
            raise FactoryError(
                ErrorCode.CONFIG_MISSING,
                f"keychain item {key} is missing; add it with the service {self._service} and the account "
                f"{key}, or remove it from `app_env_keys`, then start again",
            )
        return value
