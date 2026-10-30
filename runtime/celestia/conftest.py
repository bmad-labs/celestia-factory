import pytest

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.config.fakes import install_config
from celestia.shared.config.load_config import load_config


@pytest.fixture
def config(tmp_path):
    """The installed default config for the node stack, with the User keys filled."""
    return load_config(install_config(tmp_path / "config", "node"), JsonschemaValidator())
