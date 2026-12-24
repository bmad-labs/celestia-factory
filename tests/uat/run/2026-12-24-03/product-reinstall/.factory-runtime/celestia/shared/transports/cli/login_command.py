import subprocess
import tomllib
from collections.abc import Callable
from pathlib import Path

from celestia.shared.config.load_config import FACTORY_FILE
from celestia.shared.domain.enums.login_state import LoginState
from celestia.utils.error_codes import Status
from celestia.utils.response import Response

OPEN_COMMAND = "open"
AUTH_LOGGED_IN = "Claude Code is logged in."
AUTH_START_FOR_URL = (
    "Claude Code is not logged in. Run `celestia start`: it starts the runner and prints the "
    "authorize URL to open."
)

type Run = Callable[..., subprocess.CompletedProcess[str]]


def open_browser(config_directory: Path) -> bool:
    """`open_browser` of `factory.toml`; true when unset or unreadable.

    The runner validated the file before it answered, so the CLI reads only this key, as it does for
    `open_iterm_on_start`.
    """
    try:
        with (config_directory / FACTORY_FILE).open("rb") as file:
            return tomllib.load(file).get("open_browser", True) is not False
    except OSError, ValueError:
        return True


def open_url(url: str, run: Run = subprocess.run) -> bool:
    """Open the authorize URL in the User's browser; False when `open` is missing or exits nonzero."""
    try:
        completed = run([OPEN_COMMAND, url], capture_output=True, check=False)
    except OSError:
        return False
    return completed.returncode == 0


def auth_summary(response: Response) -> str:
    """`celestia auth` in one sentence: the state and the URL while a login waits."""
    if response.status is not Status.OK:
        return response.message
    data = response.data or {}
    state = data.get("state")
    if state == "verified":
        return f"Claude Code is logged in ({data.get('method', 'none')})."
    if state == "pending":
        return f"Claude Code is not logged in. A login waits: {data.get('url')}"
    return "Claude Code is not logged in; run `celestia login`."


def auth_before_runner(state: LoginState) -> str:
    """`celestia auth` with no runner: the state, and `celestia start` as the next step.

    No authorize URL exists before a runner holds a login child, so the sentence names the command
    that prints one (FR-44, `error-codes.md`).
    """
    return AUTH_LOGGED_IN if state is LoginState.VERIFIED else AUTH_START_FOR_URL


def login_summary(response: Response, action: str) -> str:
    """`celestia login` in one sentence, with the URL the User must open."""
    if response.status is not Status.OK:
        return response.message
    data = response.data or {}
    url = data.get("url")
    if action == "start" and isinstance(url, str) and url:
        return f"Sign in at {url}, then run: celestia login --code <code>"
    return response.message
