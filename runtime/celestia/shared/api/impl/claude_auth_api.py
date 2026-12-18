import contextlib
import json
import os
import pty
import re
import select
import signal
import subprocess
import time
from collections.abc import Callable, Mapping
from datetime import timedelta
from pathlib import Path

from celestia.shared.domain.apis.claude_auth_api import LoginAttempt
from celestia.shared.domain.constants.timings import (
    CLAUDE_AUTH_STATUS_TIMEOUT,
    LOGIN_STOP_TIMEOUT,
    LOGIN_URL_TIMEOUT,
)
from celestia.shared.domain.types.auth_status import AuthStatus
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

type Run = Callable[..., subprocess.CompletedProcess[str]]
type Spawn = Callable[..., subprocess.Popen[bytes]]

# The paste-code login prints one line holding the authorize URL (FR-39, AD-25). Claude Code 2.1.308
# prints it as an OSC-8 hyperlink, `ESC]8;;<url>BEL<url>ESC]8;;BEL`, so the class stops at every control
# character and never runs into the duplicate or the BEL/ESC that follows it.
AUTHORIZE_URL = re.compile(r"https://claude\.com/cai/oauth/authorize[^\s\x00-\x1f]*")
# The URL ends a sentence, so a trailing full stop is not part of it.
URL_TRAILING = ".,;)"
READ_POLL_SECONDS = 0.2
URL_SETTLE = timedelta(seconds=0.2)
# The tail of the child's output that a refusal can name; it bounds the memory a chatty child can use.
PRINTED_LIMIT_BYTES = 16384
PUMP_READS = 16


class ClaudeAuthProcessApi:
    """The Factory-owned `claude auth` commands, in the Factory config folder (AD-25).

    `start_login` keeps a `claude auth login` child under a PTY, so it prints the authorize URL without
    needing a browser and waits for the code; the URL never reaches a log.
    """

    def __init__(
        self,
        tools: Path,
        config_folder: Path,
        run: Run = subprocess.run,
        spawn: Spawn = subprocess.Popen,
        own_environment: Mapping[str, str] = os.environ,
        url_timeout: timedelta = LOGIN_URL_TIMEOUT,
    ) -> None:
        self._tools = tools
        self._config_folder = config_folder
        self._run = run
        self._spawn = spawn
        self._own_environment = own_environment
        self._url_timeout = url_timeout

    def binary(self, pin: str) -> str:
        return str(self._tools / pin / "claude")

    def status(self, pin: str) -> AuthStatus:
        try:
            completed = self._run(
                [self.binary(pin), "auth", "status", "--json"],
                capture_output=True,
                encoding="utf-8",
                errors="replace",
                timeout=CLAUDE_AUTH_STATUS_TIMEOUT.total_seconds(),
                check=False,
                env=self._environment(),
            )
        except OSError, subprocess.TimeoutExpired:
            raise FactoryError(
                ErrorCode.UNKNOWN, "claude auth status --json did not answer; the runner log has the detail"
            ) from None
        try:
            document = json.loads(completed.stdout)
        except ValueError:
            document = None
        if not isinstance(document, dict) or not isinstance(document.get("loggedIn"), bool):
            raise FactoryError(
                ErrorCode.UNKNOWN,
                "claude auth status --json printed no login state; the runner log has the detail",
            )
        method = document.get("authMethod")
        return AuthStatus(document["loggedIn"], method if isinstance(method, str) and method else "none")

    def start_login(self, pin: str, timeout: timedelta) -> LoginAttempt:
        """Run `claude auth login` with a PTY, keep it, and return the first authorize URL."""
        master, slave = pty.openpty()
        try:
            process = self._spawn(
                [self.binary(pin), "auth", "login"],
                stdin=slave,
                stdout=slave,
                stderr=slave,
                env=self._environment(),
                start_new_session=True,
                close_fds=True,
            )
        except OSError as error:
            os.close(master)
            os.close(slave)
            raise FactoryError(
                ErrorCode.UNKNOWN,
                f"claude auth login did not start: {error}; the runner log has the detail",
            ) from None
        os.close(slave)
        child = PtyLoginChild(process, master)
        read_timeout = min(timeout, self._url_timeout)
        url = _authorize_url(master, read_timeout)
        # A URL with no live child behind it is a dead sign-in: the code would reach nobody. A child that
        # prints the URL and then ends is still running at the instant the URL is read, so it gets a moment.
        if url is None or child.wait_for_end(URL_SETTLE):
            child.stop()
            raise FactoryError(
                ErrorCode.UNKNOWN,
                "claude auth login printed no sign-in URL; run `celestia login` again",
            )
        return LoginAttempt(url, child)

    def submit_code(self, attempt: LoginAttempt, code: str) -> None:
        attempt.child.write(code)

    def stop(self, attempt: LoginAttempt) -> None:
        attempt.child.stop()

    def _environment(self) -> dict[str, str]:
        return {**self._own_environment, "CLAUDE_CONFIG_DIR": str(self._config_folder)}


class PtyLoginChild:
    """One `claude auth login` child on a PTY: its stdin is the master side, and it has its own group."""

    def __init__(self, process: subprocess.Popen[bytes], master: int) -> None:
        self._process = process
        self._master: int | None = master
        self._printed = b""

    def write(self, text: str) -> None:
        if self._master is None:
            raise OSError("the login child has no terminal")
        # A raw-mode TUI submits on CR; a cooked-mode terminal maps CR to LF (ICRNL), so CR works in both.
        os.write(self._master, (text.rstrip("\r\n") + "\r").encode("utf-8"))

    def is_running(self) -> bool:
        return self._process.poll() is None

    def output(self) -> str:
        self._pump(0.0)
        text, self._printed = self._printed, b""
        return text.decode("utf-8", "replace")

    def wait_for_end(self, timeout: timedelta) -> bool:
        """Wait for the end while reading the terminal.

        macOS drops the output nobody has read when the child's last slave descriptor closes, so what the
        child printed before it ended is kept here, as it arrives, for `output()`.
        """
        deadline = time.monotonic() + timeout.total_seconds()
        while self._process.poll() is None:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                return False
            self._pump(min(READ_POLL_SECONDS, remaining))
        self._pump(0.0)
        return True

    def _pump(self, wait: float) -> None:
        """Keep the tail of what the terminal holds; sleep `wait` s when it holds nothing or has ended.

        One call reads at most `PUMP_READS` chunks, so a child that never stops printing cannot hold it.
        """
        if self._master is None:
            time.sleep(wait)
            return
        try:
            for index in range(PUMP_READS):
                ready, _written, _failed = select.select([self._master], [], [], wait if index == 0 else 0)
                if not ready:
                    return
                chunk = os.read(self._master, 4096)
                if not chunk:
                    time.sleep(wait)
                    return
                self._printed = (self._printed + chunk)[-PRINTED_LIMIT_BYTES:]
        except OSError:
            time.sleep(wait)

    def stop(self) -> None:
        master, self._master = self._master, None
        if master is not None:
            with contextlib.suppress(OSError):
                os.close(master)
        if self._process.poll() is not None:
            return
        _signal(self._process, signal.SIGTERM)
        try:
            self._process.wait(timeout=LOGIN_STOP_TIMEOUT.total_seconds())
        except subprocess.TimeoutExpired:
            _signal(self._process, signal.SIGKILL)
            with contextlib.suppress(subprocess.TimeoutExpired):
                self._process.wait(timeout=LOGIN_STOP_TIMEOUT.total_seconds())


def _signal(process: subprocess.Popen[bytes], number: int) -> None:
    """Signal the child's group, so a helper it started ends with it.

    A gone child is not an error: its group answers `ProcessLookupError`, and a child on its exit path,
    not yet reaped, answers `PermissionError` (macOS, errno 1). Both mean "already stopped".
    """
    with contextlib.suppress(ProcessLookupError, PermissionError):
        os.killpg(process.pid, number)


def _authorize_url(master: int, timeout: timedelta) -> str | None:
    """The first authorize URL the child prints, or None when it prints none before it ends or time runs out.

    A match counts only when a character that cannot be in a URL follows it: one read can end inside the
    URL. A URL at the very end of the output counts when the child ends or the wait runs out.
    """
    deadline = time.monotonic() + timeout.total_seconds()
    text = ""
    while time.monotonic() < deadline:
        remaining = max(0.0, deadline - time.monotonic())
        try:
            ready, _written, _failed = select.select([master], [], [], min(READ_POLL_SECONDS, remaining))
            chunk = os.read(master, 4096) if ready else None
        except OSError:
            break
        if chunk is None:
            continue
        if not chunk:
            break
        text += chunk.decode("utf-8", "replace")
        match = AUTHORIZE_URL.search(text)
        if match is not None and match.end() < len(text):
            return _trimmed(match)
    match = AUTHORIZE_URL.search(text)
    return _trimmed(match) if match is not None else None


def _trimmed(match: re.Match[str]) -> str:
    return match.group(0).rstrip(URL_TRAILING)
