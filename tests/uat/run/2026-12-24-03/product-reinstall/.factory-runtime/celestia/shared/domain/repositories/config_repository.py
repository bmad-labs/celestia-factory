from typing import Protocol

from celestia.shared.domain.entities.config import Config


class ConfigRepository(Protocol):
    def load(self) -> Config:
        """Read and check every config file now.

        Raises `FactoryError` `CF604` for an empty required setting, `CF608` for any other problem.
        """
        ...
