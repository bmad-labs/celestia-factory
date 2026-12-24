import json
import os
import urllib.error
import urllib.parse
import urllib.request
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from celestia.shared.api.impl.app_jwt import app_jwt
from celestia.shared.domain.apis.keychain_api import KeychainApi
from celestia.shared.domain.constants.timings import APP_TOKEN_RENEWAL_INTERVAL, GITHUB_CALL_TIMEOUT
from celestia.shared.domain.types.app_identity import AppIdentity
from celestia.shared.domain.types.github_repo import GitHubRepo
from celestia.shared.files.repositories.factory_files import fsync_directory, write_all
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

GITHUB_API = "https://api.github.com"
_HEADERS = {
    "Accept": "application/vnd.github+json",
    "X-GitHub-Api-Version": "2022-11-28",
    "User-Agent": "celestia-factory",
}

type UrlOpen = Callable[..., Any]


class GitHubAppTokenApi:
    """Mints the Factory App's installation token over HTTPS; `gh` cannot sign the App JWT (D22).

    The App key is read from the keychain once and kept in memory only (AD-22). The App identity is
    cached in a file, so a runner restarted while GitHub is down can still commit locally.
    """

    def __init__(
        self,
        keychain: KeychainApi,
        repo: GitHubRepo,
        app_id: int,
        installation_id: int,
        token_path: Path,
        identity_path: Path,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
        urlopen: UrlOpen = urllib.request.urlopen,
    ) -> None:
        self._keychain = keychain
        self._repo = repo
        self._app_id = app_id
        self._installation_id = installation_id
        self._token_path = token_path
        self._identity_path = identity_path
        self._now = now
        self._urlopen = urlopen
        self._private_key: str | None = None
        self._token: str | None = None
        self._minted_at: datetime | None = None
        self._identity: AppIdentity | None = None

    def current(self) -> str:
        if self._token is None or self._minted_at is None:
            return self.renew()
        if self._now() - self._minted_at >= APP_TOKEN_RENEWAL_INTERVAL:
            return self.renew()
        return self._token

    def renew(self) -> str:
        minted_at = self._now()
        path = f"/app/installations/{self._installation_id}/access_tokens"
        token = self._call("POST", path, self._jwt(), "token", str)
        _write_private(self._token_path, token.encode("ascii"))
        self._token, self._minted_at = token, minted_at
        return token

    def identity(self) -> AppIdentity:
        if self._identity is None:
            try:
                slug = self._call("GET", "/app", self._jwt(), "slug", str)
                bot_user_id = self._call(
                    "GET", f"/users/{urllib.parse.quote(slug + '[bot]')}", self.current(), "id", int
                )
            except FactoryError as error:
                cached = self._cached_identity()
                if error.error_code is not ErrorCode.GITHUB_UNAVAILABLE or cached is None:
                    raise
                self._identity = cached
            else:
                self._identity = AppIdentity(slug, bot_user_id)
                document = {"slug": slug, "bot_user_id": bot_user_id}
                _write_private(self._identity_path, json.dumps(document).encode("utf-8"))
        return self._identity

    def _cached_identity(self) -> AppIdentity | None:
        try:
            document = json.loads(self._identity_path.read_text(encoding="utf-8"))
            return AppIdentity(document["slug"], document["bot_user_id"])
        except OSError, ValueError, KeyError, TypeError:
            return None

    def _jwt(self) -> str:
        if self._private_key is None:
            service = f"celestia.{self._repo.slug}.app-key"
            secret = self._keychain.read(service, str(self._app_id))
            if secret is None:
                raise FactoryError(ErrorCode.CONFIG_MISSING, f"keychain item {service} is missing")
            self._private_key = secret
        try:
            return app_jwt(self._private_key, self._app_id, self._now())
        except ValueError:
            service = f"celestia.{self._repo.slug}.app-key"
            raise FactoryError(
                ErrorCode.CONFIG_INVALID,
                f"keychain item {service} does not hold an unencrypted RSA private key",
            ) from None

    def _call[T](self, method: str, path: str, bearer: str, field: str, field_type: type[T]) -> T:
        """One GitHub REST call; the answer's `field`, which must have `field_type`."""
        request = urllib.request.Request(
            GITHUB_API + path,
            method=method,
            headers={**_HEADERS, "Authorization": f"Bearer {bearer}"},
        )
        try:
            with self._urlopen(request, timeout=GITHUB_CALL_TIMEOUT.total_seconds()) as answer:
                body = answer.read()
        except urllib.error.HTTPError as error:
            message = _github_message(error)
            code = (
                ErrorCode.GITHUB_UNAVAILABLE if _wait_and_retry(error, message) else ErrorCode.GITHUB_REJECTED
            )
            raise FactoryError(code, f"{method} {path}: HTTP {error.code} {message}") from None
        except OSError as error:
            raise FactoryError(ErrorCode.GITHUB_UNAVAILABLE, f"{method} {path}: {error}") from None
        try:
            value = json.loads(body)[field]
        except ValueError, TypeError, KeyError, IndexError:
            value = None
        if not isinstance(value, field_type) or isinstance(value, bool):
            raise FactoryError(ErrorCode.GITHUB_REJECTED, f"{method} {path}: the answer has no valid {field}")
        return value


def _wait_and_retry(error: urllib.error.HTTPError, message: str) -> bool:
    """A server fault or a rate limit: GitHub may answer later, so the call counts as unavailable."""
    if error.code >= 500 or error.code == 429:
        return True
    rate_limited = error.headers is not None and error.headers.get("retry-after") is not None
    return error.code == 403 and (rate_limited or "rate limit" in message.lower())


def _write_private(path: Path, data: bytes) -> None:
    """Temp file, `fsync`, rename, folder `fsync`; file `0600` in a `0700` folder."""
    path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    temporary = path.with_name(path.name + ".tmp")
    descriptor = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    try:
        os.fchmod(descriptor, 0o600)
        write_all(descriptor, data)
        os.fsync(descriptor)
    finally:
        os.close(descriptor)
    os.replace(temporary, path)
    fsync_directory(path.parent)


def _github_message(error: urllib.error.HTTPError) -> str:
    try:
        return json.loads(error.read()).get("message", "")
    except OSError, ValueError, AttributeError:
        return ""
