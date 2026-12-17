import time
from collections.abc import Callable

from celestia.modules.auth.models.presenters.login_presenter import LoginPresenter
from celestia.shared.domain.apis.clipboard_api import ClipboardApi
from celestia.shared.domain.apis.runner_api import RunnerApi
from celestia.shared.domain.constants.timings import LOGIN_CLIPBOARD_POLL, LOGIN_STATUS_POLL
from celestia.shared.domain.enums.login_state import LoginState
from celestia.shared.domain.rules.login_code_shape import login_code_shape
from celestia.utils.error_codes import ErrorCode, Status
from celestia.utils.factory_error import FactoryError
from celestia.utils.response import Response

WAITING = "Waiting for you to click Copy code…"
NOT_A_CODE = "The clipboard value is not a code; still waiting."
LOGGED_IN = "Claude Code is logged in."
CODE_REJECTED = "The code was rejected; run `celestia login --clipboard` again."
LOGIN_ENDED = "The login ended."

STATUS_EVERY_TICKS = int(LOGIN_STATUS_POLL // LOGIN_CLIPBOARD_POLL)


def _ignore(*_args: object) -> None:
    return None


class WaitForLoginCodeUseCase:
    """`celestia login --clipboard`: wait for a new code-shaped clipboard value and send it once.

    It calls `control.login start` first, so an Agent caller is refused `CF201` before any clipboard read.
    The baseline clipboard value is ignored, a code is sent once, and no clipboard value or code reaches
    stdout, stderr, an exception message or a log.
    """

    def __init__(
        self,
        runner: RunnerApi,
        clipboard: ClipboardApi,
        open_authorize_url: Callable[[str], None] = _ignore,
        report: Callable[[str], None] | None = None,
        sleep: Callable[[float], None] = time.sleep,
    ) -> None:
        self._runner = runner
        self._clipboard = clipboard
        self._open_authorize_url = open_authorize_url
        self._report = report or _ignore
        self._sleep = sleep

    def execute(self) -> LoginPresenter:
        response = self._call("start")
        if response.status is not Status.OK:
            raise FactoryError(response.error_code, response.message)
        state = (response.data or {}).get("state")
        if state == LoginState.VERIFIED:
            return LoginPresenter(LoginState.VERIFIED, message=LOGGED_IN)
        if state != LoginState.PENDING:
            return LoginPresenter(LoginState.NONE, message=LOGIN_ENDED)
        url = (response.data or {}).get("url")
        baseline = self._clipboard.read()
        retry = 0
        while baseline is None:
            self._sleep(LOGIN_CLIPBOARD_POLL.total_seconds())
            retry += 1
            if retry % STATUS_EVERY_TICKS == 0:
                ended = self._status_outcome()
                if ended is not None:
                    return ended
            baseline = self._clipboard.read()
        baseline_code = baseline.strip() if login_code_shape(baseline) else None
        last_seen = baseline
        if isinstance(url, str) and url:
            self._open_authorize_url(url)
        self._report(WAITING)
        sent: set[str] = set()
        tick = 0
        while True:
            self._sleep(LOGIN_CLIPBOARD_POLL.total_seconds())
            tick += 1
            if tick % STATUS_EVERY_TICKS == 0:
                ended = self._status_outcome()
                if ended is not None:
                    return ended
            value = self._clipboard.read()
            if value is None or value == "" or value == last_seen or value == baseline:
                continue
            if baseline_code is not None and value.strip() == baseline_code:
                continue
            last_seen = value
            if not login_code_shape(value):
                self._report(NOT_A_CODE)
                continue
            code = value.strip()
            if code in sent:
                continue
            sent.add(code)
            outcome = self._send_code(code)
            if outcome is not None:
                return outcome

    def _call(self, action: str, code: str | None = None) -> Response:
        params = {"action": action}
        if code is not None:
            params["code"] = code
        return Response.from_dict(self._runner.call("control.login", params))

    def _status_outcome(self) -> LoginPresenter | None:
        response = self._call("status")
        if response.status is not Status.OK:
            raise FactoryError(response.error_code, response.message)
        return self._outcome(response)

    def _send_code(self, code: str) -> LoginPresenter | None:
        response = self._call("code", code=code)
        if response.status is not Status.OK:
            if response.error_code is ErrorCode.LOGIN_REQUIRED:
                raise FactoryError(ErrorCode.LOGIN_REQUIRED, CODE_REJECTED)
            raise FactoryError(response.error_code, response.message)
        return self._outcome(response)

    def _outcome(self, response: Response) -> LoginPresenter | None:
        state = (response.data or {}).get("state")
        if state == LoginState.VERIFIED:
            return LoginPresenter(LoginState.VERIFIED, message=LOGGED_IN)
        if state != LoginState.PENDING:
            return LoginPresenter(LoginState.NONE, message=LOGIN_ENDED)
        return None
