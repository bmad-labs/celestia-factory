import subprocess

import pytest

from celestia.shared.api.impl.macos_keychain_api import MacosKeychainApi
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

SERVICE = "celestia.acme-shop.app-key"
ACCOUNT = "123456"
PEM = "-----BEGIN RSA PRIVATE KEY-----\nMIIB\n-----END RSA PRIVATE KEY-----"


class FakeRun:
    def __init__(self, returncode=0, stdout="", stderr=""):
        self.result = subprocess.CompletedProcess([], returncode, stdout, stderr)
        self.argv = None

    def __call__(self, argv, **options):
        self.argv = argv
        return self.result


def test_should_return_the_secret_when_the_item_exists():
    # Arrange
    mock_run = FakeRun(stdout="s3cret\n")
    target = MacosKeychainApi(mock_run)

    # Act
    result = target.read(SERVICE, ACCOUNT)

    # Assert
    assert result == "s3cret"
    assert mock_run.argv == ["security", "find-generic-password", "-s", SERVICE, "-a", ACCOUNT, "-w"]


def test_should_return_none_when_the_item_is_missing():
    # Arrange
    mock_run = FakeRun(returncode=44, stderr="The specified item could not be found in the keychain.")
    target = MacosKeychainApi(mock_run)

    # Act
    result = target.read(SERVICE, ACCOUNT)

    # Assert
    assert result is None


@pytest.mark.parametrize(
    ("stdout", "expected"),
    [(PEM.encode().hex() + "\n", PEM), ("deadbeef\n", "deadbeef"), ("414243\n", "414243")],
)
def test_should_decode_hex_only_when_it_holds_a_pem_key(stdout, expected):
    # Arrange
    mock_run = FakeRun(stdout=stdout)
    target = MacosKeychainApi(mock_run)

    # Act
    result = target.read(SERVICE, ACCOUNT)

    # Assert
    assert result == expected


def test_should_raise_cf604_naming_the_item_and_reason_when_security_fails_otherwise():
    # Arrange
    mock_run = FakeRun(returncode=36, stderr="User interaction is not allowed.")
    target = MacosKeychainApi(mock_run)

    # Act
    act = lambda: target.read(SERVICE, ACCOUNT)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.CONFIG_MISSING
    assert SERVICE in raised.value.message
    assert "User interaction is not allowed." in raised.value.message
