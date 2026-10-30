from pathlib import Path

from celestia.shared.config.load_config import ConfigError, load_config
from celestia.shared.domain.apis.schema_validator import SchemaValidator
from celestia.shared.domain.entities.config import Config
from celestia.utils.factory_error import FactoryError


class TomlConfigRepository:
    """The config folder of the runtime, read again on every load."""

    def __init__(self, config_directory: Path, validator: SchemaValidator) -> None:
        self._config_directory = config_directory
        self._validator = validator

    def load(self) -> Config:
        try:
            return load_config(self._config_directory, self._validator)
        except ConfigError as error:
            raise FactoryError(error.error_code, error.message) from None
