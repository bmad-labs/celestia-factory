import base64
import hashlib
import io
import json
import stat
import urllib.error
from datetime import UTC, datetime, timedelta

import pytest

from celestia.shared.api.impl.app_jwt import SHA256_DIGEST_INFO
from celestia.shared.api.impl.fakes import TEST_KEY_E
from celestia.shared.api.impl.github_app_token_api import GitHubAppTokenApi
from celestia.shared.domain.types.app_identity import AppIdentity
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, 0, tzinfo=UTC)
REPO = GitHubRepo("acme", "shop")
APP_ID = 123456
INSTALLATION_ID = 987
MINT_URL = f"https://api.github.com/app/installations/{INSTALLATION_ID}/access_tokens"


class FakeKeychain:
    def __init__(self, secret):
        self.secret = secret
        self.reads = []

    def read(self, service, account):
        self.reads.append((service, account))
        return self.secret


class FakeAnswer(io.BytesIO):
    pass


class FakeUrlOpen:
    """GitHub's REST API, answering each URL from a table; a value that is an int is an HTTP error."""

    def __init__(self, answers):
        self.answers = answers
        self.requests = []
        self.minted = 0

    def __call__(self, request, timeout):
        self.requests.append(request)
        answer = self.answers[request.full_url]
        if isinstance(answer, BaseException):
            raise answer
        if isinstance(answer, tuple):
            code, message, headers = answer
            body = io.BytesIO(json.dumps({"message": message}).encode())
            raise urllib.error.HTTPError(request.full_url, code, "error", headers, body)
        if isinstance(answer, int):
            body = io.BytesIO(json.dumps({"message": "Bad credentials"}).encode())
            raise urllib.error.HTTPError(request.full_url, answer, "error", {}, body)
        if isinstance(answer, bytes):
            return FakeAnswer(answer)
        if request.full_url == MINT_URL:
            self.minted += 1
            answer = {"token": f"ghs_token{self.minted}", "expires_at": "2026-11-02T10:00:00Z"}
        return FakeAnswer(json.dumps(answer).encode())


class Clock:
    def __init__(self):
        self.time = NOW

    def __call__(self):
        return self.time


def _target(tmp_path, pem, urlopen=None, clock=None, keychain=None):
    return GitHubAppTokenApi(
        keychain or FakeKeychain(pem),
        REPO,
        APP_ID,
        INSTALLATION_ID,
        tmp_path / "secrets/app-token",
        tmp_path / "registry/app-identity.json",
        clock or Clock(),
        urlopen or FakeUrlOpen({MINT_URL: None}),
    )


def _verifies(jwt, modulus):
    signing_input, _, signature = jwt.rpartition(".")
    decoded = int.from_bytes(base64.urlsafe_b64decode(signature + "=" * (-len(signature) % 4)), "big")
    digest_info = SHA256_DIGEST_INFO + hashlib.sha256(signing_input.encode()).digest()
    return pow(decoded, TEST_KEY_E, modulus).to_bytes(256, "big").endswith(digest_info)


def test_should_mint_with_one_signed_call_and_write_the_token_file_when_renewed(
    tmp_path, pkcs1_key_pem, test_key_modulus
):
    # Arrange
    mock_urlopen = FakeUrlOpen({MINT_URL: None})
    target = _target(tmp_path, pkcs1_key_pem, mock_urlopen)

    # Act
    result = target.renew()

    # Assert
    assert result == "ghs_token1"
    [request] = mock_urlopen.requests
    assert (request.get_method(), request.full_url) == ("POST", MINT_URL)
    assert _verifies(request.get_header("Authorization").removeprefix("Bearer "), test_key_modulus)
    token_file = tmp_path / "secrets/app-token"
    assert token_file.read_text() == "ghs_token1"
    assert stat.S_IMODE(token_file.stat().st_mode) == 0o600
    assert sorted(path.name for path in tmp_path.rglob("*")) == ["app-token", "secrets"]
    assert stat.S_IMODE((tmp_path / "secrets").stat().st_mode) == 0o700


def test_should_read_the_keychain_item_of_the_repo_once_when_renewed_twice(tmp_path, pkcs1_key_pem):
    # Arrange
    mock_keychain = FakeKeychain(pkcs1_key_pem)
    target = _target(tmp_path, pkcs1_key_pem, keychain=mock_keychain)
    target.renew()

    # Act
    target.renew()

    # Assert
    assert mock_keychain.reads == [("celestia.acme-shop.app-key", str(APP_ID))]


@pytest.mark.parametrize(
    ("age", "expected"), [(timedelta(minutes=54), "ghs_token1"), (timedelta(minutes=55), "ghs_token2")]
)
def test_should_mint_again_only_when_the_token_is_55_minutes_old(tmp_path, pkcs1_key_pem, age, expected):
    # Arrange
    clock = Clock()
    target = _target(tmp_path, pkcs1_key_pem, clock=clock)
    target.current()
    clock.time = NOW + age

    # Act
    result = target.current()

    # Assert
    assert result == expected


def test_should_refuse_with_cf604_naming_the_item_when_the_key_is_missing(tmp_path):
    # Arrange
    mock_urlopen = FakeUrlOpen({MINT_URL: None})
    target = _target(tmp_path, None, mock_urlopen)

    # Act
    act = lambda: target.renew()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.CONFIG_MISSING
    assert "celestia.acme-shop.app-key" in raised.value.message
    assert mock_urlopen.requests == []


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        (401, ErrorCode.GITHUB_REJECTED),
        (502, ErrorCode.GITHUB_UNAVAILABLE),
        (429, ErrorCode.GITHUB_UNAVAILABLE),
        ((403, "API rate limit exceeded", {}), ErrorCode.GITHUB_UNAVAILABLE),
        (
            (403, "You have exceeded a secondary rate limit", {"Retry-After": "60"}),
            ErrorCode.GITHUB_UNAVAILABLE,
        ),
        ((403, "Resource not accessible by integration", {}), ErrorCode.GITHUB_REJECTED),
        (b"[]", ErrorCode.GITHUB_REJECTED),
        (b'{"expires_at": "2026-11-02T10:00:00Z"}', ErrorCode.GITHUB_REJECTED),
        (b"not json", ErrorCode.GITHUB_REJECTED),
        (TimeoutError("timed out"), ErrorCode.GITHUB_UNAVAILABLE),
        (urllib.error.URLError("no route"), ErrorCode.GITHUB_UNAVAILABLE),
    ],
)
def test_should_raise_and_write_no_token_when_the_mint_fails(tmp_path, pkcs1_key_pem, answer, expected):
    # Arrange
    target = _target(tmp_path, pkcs1_key_pem, FakeUrlOpen({MINT_URL: answer}))

    # Act
    act = lambda: target.renew()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is expected
    assert not (tmp_path / "secrets/app-token").exists()


@pytest.mark.parametrize(
    "secret",
    [
        "-----BEGIN EC PRIVATE KEY-----\nMHcCAQEE\n-----END EC PRIVATE KEY-----\n",
        "-----BEGIN ENCRYPTED PRIVATE KEY-----\nMIIFHDBOBgkq\n-----END ENCRYPTED PRIVATE KEY-----\n",
        "-----BEGIN RSA PRIVATE KEY-----\n!!!notbase64\n-----END RSA PRIVATE KEY-----\n",
        "-----BEGIN RSA PRIVATE KEY-----\nMAA=\n-----END RSA PRIVATE KEY-----\n",
        "-----BEGIN PRIVATE KEY-----\nMAMCAQA=\n-----END PRIVATE KEY-----\n",
    ],
)
def test_should_refuse_with_cf608_naming_the_item_when_the_key_is_not_usable(tmp_path, secret):
    # Arrange
    target = _target(tmp_path, secret)

    # Act
    act = lambda: target.renew()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.CONFIG_INVALID
    assert "celestia.acme-shop.app-key" in raised.value.message


IDENTITY_ANSWERS = {
    MINT_URL: None,
    "https://api.github.com/app": {"slug": "celestia-factory"},
    "https://api.github.com/users/celestia-factory%5Bbot%5D": {"id": 4242},
}


def test_should_cache_the_identity_privately_when_github_answers(tmp_path, pkcs1_key_pem):
    # Arrange
    target = _target(tmp_path, pkcs1_key_pem, FakeUrlOpen(IDENTITY_ANSWERS))

    # Act
    target.identity()

    # Assert
    cache = tmp_path / "registry/app-identity.json"
    assert json.loads(cache.read_text()) == {"slug": "celestia-factory", "bot_user_id": 4242}
    assert stat.S_IMODE(cache.stat().st_mode) == 0o600


def test_should_use_the_cached_identity_when_github_does_not_answer(tmp_path, pkcs1_key_pem):
    # Arrange
    _target(tmp_path, pkcs1_key_pem, FakeUrlOpen(IDENTITY_ANSWERS)).identity()
    target = _target(
        tmp_path, pkcs1_key_pem, FakeUrlOpen({**IDENTITY_ANSWERS, "https://api.github.com/app": 503})
    )

    # Act
    result = target.identity()

    # Assert
    assert result == AppIdentity("celestia-factory", 4242)


@pytest.mark.parametrize(
    ("answer", "expected"), [(503, ErrorCode.GITHUB_UNAVAILABLE), (401, ErrorCode.GITHUB_REJECTED)]
)
def test_should_raise_when_identity_fails_and_no_cache_serves(tmp_path, pkcs1_key_pem, answer, expected):
    # Arrange
    target = _target(
        tmp_path, pkcs1_key_pem, FakeUrlOpen({**IDENTITY_ANSWERS, "https://api.github.com/app": answer})
    )

    # Act
    act = lambda: target.identity()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is expected
    assert not (tmp_path / "registry/app-identity.json").exists()


def test_should_tighten_the_secrets_folder_when_it_is_too_open(tmp_path, pkcs1_key_pem):
    # Arrange
    (tmp_path / "secrets").mkdir(mode=0o755)
    target = _target(tmp_path, pkcs1_key_pem)

    # Act
    target.renew()

    # Assert
    assert stat.S_IMODE((tmp_path / "secrets").stat().st_mode) == 0o700


def test_should_read_slug_and_bot_user_id_once_when_identity_is_asked_twice(tmp_path, pkcs1_key_pem):
    # Arrange
    mock_urlopen = FakeUrlOpen(
        {
            MINT_URL: None,
            "https://api.github.com/app": {"slug": "celestia-factory"},
            "https://api.github.com/users/celestia-factory%5Bbot%5D": {"id": 4242},
        }
    )
    target = _target(tmp_path, pkcs1_key_pem, mock_urlopen)
    target.identity()

    # Act
    result = target.identity()

    # Assert
    assert result == AppIdentity("celestia-factory", 4242)
    assert [request.full_url for request in mock_urlopen.requests] == [
        "https://api.github.com/app",
        MINT_URL,
        "https://api.github.com/users/celestia-factory%5Bbot%5D",
    ]
