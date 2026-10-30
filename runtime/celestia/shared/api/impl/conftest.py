import pytest

from celestia.shared.api.impl.fakes import TEST_KEY_P, TEST_KEY_Q, pkcs1_pem, pkcs8_pem


@pytest.fixture
def test_key_modulus() -> int:
    return TEST_KEY_P * TEST_KEY_Q


@pytest.fixture
def pkcs1_key_pem() -> str:
    return pkcs1_pem()


@pytest.fixture
def pkcs8_key_pem() -> str:
    return pkcs8_pem()
