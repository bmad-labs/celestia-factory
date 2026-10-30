import pytest

from celestia.modules.publishing.usecases.fakes import FakeAppToken


@pytest.fixture
def mock_app_token():
    return FakeAppToken()
