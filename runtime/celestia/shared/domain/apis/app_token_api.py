from typing import Protocol

from celestia.shared.domain.types.app_identity import AppIdentity


class AppTokenApi(Protocol):
    """The Factory App's installation token, owned by the runner (AD-14).

    A failure raises `FactoryError`: `CF604` keychain item missing, `CF501` GitHub did not answer,
    `CF502` GitHub refused.
    """

    def current(self) -> str:
        """The token in memory; a new one when there is none or it is due for renewal."""
        ...

    def renew(self) -> str:
        """Mint a new token now and write it to `secrets/app-token`."""
        ...

    def identity(self) -> AppIdentity: ...
