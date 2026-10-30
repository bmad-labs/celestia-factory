from datetime import UTC, datetime

import pytest

from celestia.shared.api.impl.app_jwt import app_jwt

NOW = datetime(2026, 11, 2, 9, 0, 0, tzinfo=UTC)
APP_ID = 123456
# `openssl dgst -sha256 -sign` over the same signing input with the conftest key.
EXPECTED_JWT = (
    "eyJhbGciOiJSUzI1NiIsInR5cCI6IkpXVCJ9."
    "eyJpYXQiOjE3OTM2MDk5NDAsImV4cCI6MTc5MzYxMDU0MCwiaXNzIjoiMTIzNDU2In0."
    "dLHoyHcnkXqSYwmAhL2u_6maZePHJ3mba-P5INfWP4rBTGdrOglQFmgEx2qltKELTznmXXgCjDXDUweIN0IhsCljIUaFRnF7u59P"
    "o2qQQGcqS9dOg41XmdUYyMmcfUdSFTGRSPghqiO-MQRgi7n8bkbAy394zKW4n5RCHKublKGjF5-KoBtnfjRjSwxSLCFrhqsqfQiW"
    "Ge06xBu2XSJ3crikPtLp5pnn1B8CDVcnnzRdIlkgdkxMvCQx2I8Y4mtewHwVGOFeEAu-ZJQga3L5LExOxMZ8APpvJRDB_5UjAesB"
    "Ew_rw-vu3NUoLFYGdLCYHiM9HS7LB-lCuNofB_Tk8Q"
)


@pytest.mark.parametrize("key_fixture", ["pkcs1_key_pem", "pkcs8_key_pem"])
def test_should_match_openssl_signature_when_a_jwt_is_signed(key_fixture, request):
    # Arrange
    key_pem = request.getfixturevalue(key_fixture)
    target = app_jwt

    # Act
    result = target(key_pem, APP_ID, NOW)

    # Assert
    assert result == EXPECTED_JWT


def test_should_raise_when_the_key_is_not_a_pem_key():
    # Arrange
    key_pem = "not a key"

    # Act
    act = lambda: app_jwt(key_pem, APP_ID, NOW)

    # Assert
    with pytest.raises(ValueError, match="not an unencrypted RSA private key PEM"):
        act()
