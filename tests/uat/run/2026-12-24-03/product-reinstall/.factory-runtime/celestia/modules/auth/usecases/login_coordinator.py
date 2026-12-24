import json
import logging
import re
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path

from celestia.modules.auth.models.presenters.auth_presenter import AuthPresenter
from celestia.modules.auth.models.presenters.login_presenter import LoginPresenter
from celestia.modules.auth.models.requests.login_request import LoginRequest
from celestia.shared.domain.apis.claude_auth_api import ClaudeAuthApi, LoginAttempt
from celestia.shared.domain.constants.timings import LOGIN_CODE_TIMEOUT
from celestia.shared.domain.entities.config import Config
from celestia.shared.domain.entities.login_session import LoginSession
from celestia.shared.domain.enums.login_state import LoginState
from celestia.shared.domain.repositories.config_repository import ConfigRepository
from celestia.shared.domain.rules.login_state import login_state
from celestia.shared.domain.types.auth_status import AuthStatus
from celestia.shared.files.repositories.factory_files import replace_file
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

logger = logging.getLogger(__name__)

VERIFIED = "Claude Code is logged in."
PENDING = "A login waits. Sign in at the URL, then run: celestia login --code <code>"
STARTED = "Sign in at the URL, then run: celestia login --code <code>"
NONE = "Claude Code is not logged in; run: celestia login"
CANCELLED = "The login was cancelled."
NO_LOGIN_WAITS = "No login waits; run `celestia login` first"
CODE_REFUSED = "Claude Code did not accept the code; check the code the page showed and run again"
CODE_REFUSED_ENDED = "Claude Code did not accept the code."
RUN_LOGIN_AGAIN = "Run `celestia login` for a new sign-in URL."
NOTHING_TO_CANCEL = "No login waits; there is nothing to cancel."
LAUNCH_REFUSED = (
    "Claude Code is not logged in. Run `celestia login`, sign in, then run `celestia login --code <code>`. "
    "No session was launched."
)
CHILD_GONE = "The login process ended; run `celestia login` again"

# The pending login answers at most one caller: the file is runner state, not a Factory record (AD-11).
LOGIN_FILE_MODE = 0o600

# What the child said can hold the URL, the echoed code or a token, so the refusal keeps one short line
# with those parts cut out (NFR-2).
SAID_LIMIT = 200
TERMINAL_SEQUENCE = re.compile(r"\x1b\][^\x07\x1b]*(?:\x07|\x1b\\)|\x1b\[[0-?]*[ -/]*[@-~]|\x1b.")
URL_TEXT = re.compile(r"https?://\S+")
TOKEN_TEXT = re.compile(r"[A-Za-z0-9_\-#.~+/=]{20,}")
CONTROL_TEXT = re.compile(r"[\x00-\x1f\x7f]")


class LoginCoordinator:
    """The one pending `claude auth login` of the Factory config folder (FR-39, AD-25).

    It starts the supervised child, keeps its authorize URL in `registry/login.json`, feeds the pasted
    code, verifies with `claude auth status --json`, and stops the child at the deadline or on cancel. No
    URL, code or token reaches a log or a Factory record.
    """

    def __init__(
        self,
        config: ConfigRepository,
        auth: ClaudeAuthApi,
        login_file: Path,
        now: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        self._config = config
        self._auth = auth
        self._login_file = login_file
        self._now = now
        self._attempt: LoginAttempt | None = None

    def read(self) -> AuthPresenter:
        """`control.auth`: the login state and how Claude Code says it is authenticated."""
        config = self._config.load()
        status, session, state = self._snapshot(config)
        url = session.url if state is LoginState.PENDING else None
        return AuthPresenter(state, status.method, url, _message(state))

    def execute(self, request: LoginRequest) -> LoginPresenter:
        """`control.login`: start, answer, read or cancel the pending login."""
        if request.action == "cancel":
            return self._cancel()
        config = self._config.load()
        if request.action == "start":
            return self._start(config)
        if request.action == "code":
            return self._code(config, request.code or "")
        _status, session, state = self._snapshot(config)
        url = session.url if state is LoginState.PENDING else None
        return LoginPresenter(state, url, _message(state))

    def expire(self) -> None:
        """The tick timer: stop the child and clear the state of a login past its deadline.

        It also clears a `login.json` that a runner which no longer exists left behind. It reads no
        config and calls no `claude`.
        """
        self._live()

    def require_login(self, reveal_url: bool = False) -> None:
        """Refuse `CF612` until Claude Code is logged in.

        `start` and every launch call it before any tmux window exists (AD-25). Only `start`, which is
        the User's call, passes `reveal_url`: its answer names the pending or new authorize URL. A launch
        refusal reaches logs, records and an Agent's inbox, so it names no URL and starts no child.
        """
        config = self._config.load()
        _status, session, state = self._snapshot(config)
        if state is LoginState.VERIFIED:
            return
        if not reveal_url:
            raise FactoryError(ErrorCode.LOGIN_REQUIRED, LAUNCH_REFUSED)
        if session is not None:
            url = session.url
        else:
            try:
                url = self._begin(config).url
            except FactoryError:
                url = None
        raise FactoryError(
            ErrorCode.LOGIN_REQUIRED,
            f"Claude Code is not logged in. {_sign_in(url)} No session was launched.",
        )

    def _snapshot(self, config: Config) -> tuple[AuthStatus, LoginSession | None, LoginState]:
        """The auth answer and the live login, with an expired or finished one cleared first."""
        status = self._auth.status(config.factory.claude_code_version)
        session = self._live()
        state = login_state(status.logged_in, session, self._now())
        if state is LoginState.VERIFIED:
            self._clear()
            session = None
        return status, session, state

    def _start(self, config: Config) -> LoginPresenter:
        status = self._auth.status(config.factory.claude_code_version)
        if status.logged_in:
            self._clear()
            return LoginPresenter(LoginState.VERIFIED, message=VERIFIED)
        session = self._live()
        if session is not None:
            # A second start changes nothing: the same URL waits for the same code.
            return LoginPresenter(LoginState.PENDING, session.url, PENDING)
        session = self._begin(config)
        return LoginPresenter(LoginState.PENDING, session.url, STARTED)

    def _cancel(self) -> LoginPresenter:
        """Stop the child and clear the state; it needs no config, so a broken `factory.toml` cannot block it."""
        waited = self._attempt is not None or self._login_file.exists()
        self._clear()
        return LoginPresenter(LoginState.NONE, message=CANCELLED if waited else NOTHING_TO_CANCEL)

    def _code(self, config: Config, code: str) -> LoginPresenter:
        session = self._live()
        if session is None or self._attempt is None:
            if self._auth.status(config.factory.claude_code_version).logged_in:
                return LoginPresenter(LoginState.VERIFIED, message=VERIFIED)
            raise FactoryError(ErrorCode.LOGIN_REQUIRED, NO_LOGIN_WAITS)
        attempt = self._attempt
        try:
            self._auth.submit_code(attempt, code)
        except OSError:
            self._clear()
            raise FactoryError(ErrorCode.LOGIN_REQUIRED, CHILD_GONE) from None
        # The child owns the credential: it saves it and ends, or ends without one. `submit_code` returns
        # when the code reaches the child's terminal, which is before either fact exists.
        ended = attempt.child.wait_for_end(LOGIN_CODE_TIMEOUT)
        if not ended:
            logger.warning("the login child did not end after the code; reading its state as it stands")
        try:
            status = self._auth.status(config.factory.claude_code_version)
        except FactoryError:
            if ended:
                self._clear()
            raise
        if status.logged_in:
            self._clear()
            return LoginPresenter(LoginState.VERIFIED, message=VERIFIED)
        if not ended:
            raise FactoryError(ErrorCode.LOGIN_REQUIRED, CODE_REFUSED)
        # An ended child cannot take another code: its URL is dead, so the next login begins a new one.
        said = _said(attempt.child.output(), code)
        self._clear()
        detail = f" The login said: {said}." if said else ""
        raise FactoryError(ErrorCode.LOGIN_REQUIRED, f"{CODE_REFUSED_ENDED}{detail} {RUN_LOGIN_AGAIN}")

    def _begin(self, config: Config) -> LoginSession:
        """Start one child and save its URL; a saved state that cannot be written stops the child."""
        timeout = timedelta(minutes=config.factory.login_timeout_min)
        attempt = self._auth.start_login(config.factory.claude_code_version, timeout)
        moment = self._now()
        session = LoginSession(attempt.url, moment, moment + timeout)
        try:
            self._write(session)
        except OSError:
            self._auth.stop(attempt)
            raise FactoryError(
                ErrorCode.UNKNOWN,
                f"{self._login_file} cannot be written; the runner log has the detail",
            ) from None
        self._attempt = attempt
        logger.info("a Claude Code login waits for its code")
        return session

    def _live(self) -> LoginSession | None:
        """The pending login, or None after clearing an expired one or one whose child this process lost."""
        session = LoginSession.from_document(self._read())
        if session is None:
            if self._attempt is not None or self._login_file.exists():
                self._clear()
            return None
        if self._attempt is None or session.expired(self._now()) or not self._attempt.child.is_running():
            self._clear()
            return None
        return session

    def _read(self) -> object:
        try:
            return json.loads(self._login_file.read_text(encoding="utf-8"))
        except FileNotFoundError:
            return None
        except OSError, ValueError:
            # The content can hold the URL: it is never logged.
            logger.warning("%s is unreadable; the pending login is cleared", self._login_file)
            return None

    def _write(self, session: LoginSession) -> None:
        replace_file(
            self._login_file, (json.dumps(session.to_document()) + "\n").encode("utf-8"), LOGIN_FILE_MODE
        )

    def _clear(self) -> None:
        attempt, self._attempt = self._attempt, None
        if attempt is not None:
            self._auth.stop(attempt)
        try:
            self._login_file.unlink()
        except FileNotFoundError:
            pass


def _message(state: LoginState) -> str:
    if state is LoginState.VERIFIED:
        return VERIFIED
    if state is LoginState.PENDING:
        return PENDING
    return NONE


def _said(output: str, code: str) -> str:
    """The last line of what the child printed, without terminal codes, the echoed code, a URL or a token."""
    plain = TERMINAL_SEQUENCE.sub("", output)
    for raw in reversed(re.split(r"[\r\n]+", plain)):
        line = raw.replace(code, "") if code else raw
        line = TOKEN_TEXT.sub("", URL_TEXT.sub("", line))
        line = " ".join(CONTROL_TEXT.sub(" ", line).split())
        if line:
            return line[:SAID_LIMIT]
    return ""


def _sign_in(url: str | None) -> str:
    if url is None:
        return "Run `celestia login` to get the sign-in URL, then run `celestia login --code <code>`."
    return f"Sign in at {url}, then run `celestia login --code <code>`."
