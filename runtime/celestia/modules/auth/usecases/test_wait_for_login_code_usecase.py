import logging

import pytest

from celestia.modules.auth.usecases.wait_for_login_code_usecase import (
    CODE_REJECTED,
    LOGGED_IN,
    LOGIN_ENDED,
    NOT_A_CODE,
    WAITING,
    WaitForLoginCodeUseCase,
)
from celestia.shared.domain.enums.login_state import LoginState
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

URL = "https://claude.com/cai/oauth/authorize?state=example"


class FakeRunner:
    """Scripted `control.login` responses; records every method and params object."""

    def __init__(self, answers) -> None:
        self._answers = list(answers)
        self.calls: list[tuple[str, dict]] = []

    def is_running(self) -> bool:
        return True

    def call(self, method: str, params: dict) -> dict:
        self.calls.append((method, dict(params)))
        answer = self._answers.pop(0)
        if isinstance(answer, BaseException):
            raise answer
        return answer

    @property
    def methods(self) -> list[str]:
        return [method for method, _ in self.calls]

    @property
    def params(self) -> list[dict]:
        return [params for _, params in self.calls]


class FakeClipboard:
    """Scripted clipboard reads; each read returns the next value, then the empty clipboard."""

    def __init__(self, values, events=None) -> None:
        self._values = list(values)
        self._events = events
        self.reads = 0

    def read(self) -> str | None:
        self.reads += 1
        if self._events is not None:
            self._events.append("read")
        return self._values.pop(0) if self._values else ""


class FakeClock:
    """The sleep of the wait loop."""

    def __init__(self) -> None:
        self.sleeps: list[float] = []

    def sleep(self, seconds: float) -> None:
        self.sleeps.append(seconds)


def _ok(state: str, url: str | None = None) -> dict:
    data = {"state": state}
    if url is not None:
        data["url"] = url
    return {"status": "ok", "code": "CF000", "message": "Done", "data": data}


def _failure(code: str, message: str = "refused") -> dict:
    return {"status": "refused", "code": code, "message": message}


def _target(runner, clipboard, clock, events=None):
    opens: list[str] = []
    reports: list[str] = []

    def open_authorize_url(url: str) -> None:
        opens.append(url)
        if events is not None:
            events.append(f"open:{url}")

    def report(line: str) -> None:
        reports.append(line)
        if events is not None:
            events.append(f"report:{line}")

    target = WaitForLoginCodeUseCase(
        runner,
        clipboard,
        open_authorize_url=open_authorize_url,
        report=report,
        sleep=clock.sleep,
    )
    return target, opens, reports


def test_should_use_the_five_plain_sentences_when_the_helper_reports():
    # Arrange
    target = (WAITING, NOT_A_CODE, LOGGED_IN, CODE_REJECTED, LOGIN_ENDED)

    # Act
    sentences = target

    # Assert
    assert sentences == (
        "Waiting for you to click Copy code…",
        "The clipboard value is not a code; still waiting.",
        "Claude Code is logged in.",
        "The code was rejected; run `celestia login --clipboard` again.",
        "The login ended.",
    )


def test_should_open_the_url_once_and_wait_when_start_returns_pending():
    # Arrange
    events: list[str] = []
    clock = FakeClock()
    mock_runner = FakeRunner([_ok("pending", URL), _ok("verified")])
    mock_clipboard = FakeClipboard([], events=events)
    target, opens, reports = _target(mock_runner, mock_clipboard, clock, events)

    # Act
    presenter = target.execute()

    # Assert
    assert presenter.state is LoginState.VERIFIED
    assert presenter.message == LOGGED_IN
    assert opens == [URL]
    assert reports == [WAITING]
    assert events[:3] == ["read", f"open:{URL}", f"report:{WAITING}"]
    assert mock_runner.methods == ["control.login", "control.login"]
    assert mock_runner.params == [{"action": "start"}, {"action": "status"}]
    assert mock_clipboard.reads == 5
    assert clock.sleeps == [1.0, 1.0, 1.0, 1.0, 1.0]


def test_should_wait_without_opening_a_url_when_start_returns_pending_with_no_url():
    # Arrange
    clock = FakeClock()
    mock_runner = FakeRunner([_ok("pending"), _ok("verified")])
    mock_clipboard = FakeClipboard([])
    target, opens, reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    presenter = target.execute()

    # Assert
    assert presenter.state is LoginState.VERIFIED
    assert opens == []
    assert reports == [WAITING]


def test_should_report_logged_in_and_read_no_clipboard_when_start_returns_verified():
    # Arrange
    clock = FakeClock()
    mock_runner = FakeRunner([_ok("verified")])
    mock_clipboard = FakeClipboard([])
    target, opens, reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    presenter = target.execute()

    # Assert
    assert presenter.state is LoginState.VERIFIED
    assert presenter.message == LOGGED_IN
    assert mock_clipboard.reads == 0
    assert opens == []
    assert reports == []
    assert clock.sleeps == []
    assert mock_runner.methods == ["control.login"]
    assert mock_runner.params == [{"action": "start"}]


def test_should_refuse_role_and_read_no_clipboard_when_start_returns_cf201():
    # Arrange
    clock = FakeClock()
    mock_runner = FakeRunner([_failure("CF201", "Your Role cannot use this command")])
    mock_clipboard = FakeClipboard([])
    target, opens, reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    act = lambda: target.execute()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.ROLE_NOT_ALLOWED
    assert raised.value.message == "Your Role cannot use this command"
    assert mock_clipboard.reads == 0
    assert opens == []
    assert reports == []
    assert clock.sleeps == []
    assert mock_runner.methods == ["control.login"]


def test_should_propagate_cf601_and_read_no_clipboard_when_the_runner_does_not_answer():
    # Arrange
    clock = FakeClock()
    error = FactoryError(ErrorCode.RUNNER_UNAVAILABLE, "The Factory runner did not answer")
    mock_runner = FakeRunner([error])
    mock_clipboard = FakeClipboard([])
    target, opens, reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    act = lambda: target.execute()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value is error
    assert mock_clipboard.reads == 0
    assert opens == []
    assert reports == []


def test_should_send_the_trimmed_new_code_once_and_report_logged_in_when_the_code_verifies():
    # Arrange
    clock = FakeClock()
    mock_runner = FakeRunner([_ok("pending", URL), _ok("verified")])
    mock_clipboard = FakeClipboard(["old-code", "  example-code\n"])
    target, opens, reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    presenter = target.execute()

    # Assert
    assert presenter.state is LoginState.VERIFIED
    assert presenter.message == LOGGED_IN
    assert mock_runner.methods == ["control.login", "control.login"]
    assert mock_runner.params == [
        {"action": "start"},
        {"action": "code", "code": "example-code"},
    ]
    assert mock_clipboard.reads == 2
    assert clock.sleeps == [1.0]
    assert opens == [URL]
    assert reports == [WAITING]


def test_should_send_the_code_once_when_the_same_clipboard_value_stays():
    # Arrange
    clock = FakeClock()
    mock_runner = FakeRunner([_ok("pending", URL), _ok("pending", URL), _ok("verified")])
    mock_clipboard = FakeClipboard(["old", "example-code", "example-code", "example-code", "example-code"])
    target, _opens, _reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    presenter = target.execute()

    # Assert
    assert presenter.state is LoginState.VERIFIED
    assert presenter.message == LOGGED_IN
    assert mock_runner.methods == ["control.login", "control.login", "control.login"]
    assert [params["action"] for params in mock_runner.params] == ["start", "code", "status"]
    assert mock_clipboard.reads == 5
    assert clock.sleeps == [1.0, 1.0, 1.0, 1.0, 1.0]


def test_should_send_the_code_once_when_a_new_value_trims_to_an_already_sent_code():
    # Arrange
    clock = FakeClock()
    mock_runner = FakeRunner([_ok("pending", URL), _ok("pending", URL), _ok("verified")])
    mock_clipboard = FakeClipboard(
        ["old", "example-code", " example-code\n", "example-code ", "example-code"]
    )
    target, _opens, _reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    presenter = target.execute()

    # Assert
    assert presenter.state is LoginState.VERIFIED
    assert [params["action"] for params in mock_runner.params] == ["start", "code", "status"]
    assert mock_runner.params[1] == {"action": "code", "code": "example-code"}
    assert mock_clipboard.reads == 5


def test_should_report_not_a_code_once_and_keep_waiting_when_the_new_value_is_not_code_shaped():
    # Arrange
    clock = FakeClock()
    mock_runner = FakeRunner([_ok("pending", URL), _ok("verified")])
    mock_clipboard = FakeClipboard(["old", "not a code", "not a code", "new-code"])
    target, _opens, reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    presenter = target.execute()

    # Assert
    assert presenter.state is LoginState.VERIFIED
    assert presenter.message == LOGGED_IN
    assert reports == [WAITING, NOT_A_CODE]
    assert mock_runner.methods == ["control.login", "control.login"]
    assert mock_runner.params[1] == {"action": "code", "code": "new-code"}
    assert mock_clipboard.reads == 4
    assert clock.sleeps == [1.0, 1.0, 1.0]


def test_should_report_not_a_code_once_for_each_new_non_code_value_when_the_value_changes():
    # Arrange
    clock = FakeClock()
    mock_runner = FakeRunner([_ok("pending", URL), _ok("verified")])
    mock_clipboard = FakeClipboard(["old", "first prose", "second prose", "new-code"])
    target, _opens, reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    presenter = target.execute()

    # Assert
    assert presenter.state is LoginState.VERIFIED
    assert reports == [WAITING, NOT_A_CODE, NOT_A_CODE]


def test_should_ignore_a_code_shaped_baseline_and_report_nothing_when_the_login_waits():
    # Arrange
    clock = FakeClock()
    mock_runner = FakeRunner([_ok("pending", URL), _ok("verified")])
    mock_clipboard = FakeClipboard(["old-code", "old-code", "new-code"])
    target, _opens, reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    presenter = target.execute()

    # Assert
    assert presenter.state is LoginState.VERIFIED
    assert reports == [WAITING]
    assert mock_runner.methods == ["control.login", "control.login"]
    assert mock_runner.params[1] == {"action": "code", "code": "new-code"}
    assert mock_clipboard.reads == 3


def test_should_ignore_a_non_code_baseline_and_report_nothing_when_the_login_waits():
    # Arrange
    clock = FakeClock()
    mock_runner = FakeRunner([_ok("pending", URL), _ok("none")])
    mock_clipboard = FakeClipboard(["old clipboard prose"])
    target, _opens, reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    presenter = target.execute()

    # Assert
    assert presenter.state is LoginState.NONE
    assert presenter.message == LOGIN_ENDED
    assert reports == [WAITING]
    assert mock_runner.methods == ["control.login", "control.login"]


@pytest.mark.parametrize("state", ["none", "expired"], ids=["none", "expired"])
def test_should_stop_with_login_ended_when_the_status_poll_ends_the_login(state):
    # Arrange
    clock = FakeClock()
    mock_runner = FakeRunner([_ok("pending", URL), _ok(state)])
    mock_clipboard = FakeClipboard(["", None, None, None, None, "late-code"])
    target, opens, reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    presenter = target.execute()

    # Assert
    assert presenter.state is LoginState.NONE
    assert presenter.message == LOGIN_ENDED
    assert reports == [WAITING]
    assert opens == [URL]
    assert mock_runner.methods == ["control.login", "control.login"]
    assert mock_runner.params == [{"action": "start"}, {"action": "status"}]
    assert mock_clipboard.reads == 5
    assert clock.sleeps == [1.0, 1.0, 1.0, 1.0, 1.0]


def test_should_stop_with_login_ended_when_the_code_call_answers_none():
    # Arrange
    clock = FakeClock()
    mock_runner = FakeRunner([_ok("pending", URL), _ok("none")])
    mock_clipboard = FakeClipboard(["old", "example-code"])
    target, _opens, reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    presenter = target.execute()

    # Assert
    assert presenter.state is LoginState.NONE
    assert presenter.message == LOGIN_ENDED
    assert reports == [WAITING]
    assert mock_runner.methods == ["control.login", "control.login"]
    assert mock_runner.params[1] == {"action": "code", "code": "example-code"}


def test_should_raise_code_rejected_and_stop_when_the_code_is_refused_cf612():
    # Arrange
    clock = FakeClock()
    mock_runner = FakeRunner([_ok("pending", URL), _failure("CF612", "Claude Code did not accept the code.")])
    mock_clipboard = FakeClipboard(["old", "wrong-code"])
    target, opens, reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    act = lambda: target.execute()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.LOGIN_REQUIRED
    assert raised.value.message == CODE_REJECTED
    assert "wrong-code" not in raised.value.message
    assert mock_runner.methods == ["control.login", "control.login"]
    assert mock_runner.params[1] == {"action": "code", "code": "wrong-code"}
    assert mock_clipboard.reads == 2
    assert clock.sleeps == [1.0]
    assert reports == [WAITING]
    assert opens == [URL]


def test_should_raise_the_runner_error_and_stop_when_the_code_call_is_refused_for_another_cause():
    # Arrange
    clock = FakeClock()
    mock_runner = FakeRunner([_ok("pending", URL), _failure("CF999", "Claude Code did not answer")])
    mock_clipboard = FakeClipboard(["old", "example-code"])
    target, _opens, _reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    act = lambda: target.execute()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN
    assert raised.value.message == "Claude Code did not answer"
    assert mock_runner.methods == ["control.login", "control.login"]
    assert clock.sleeps == [1.0]


def test_should_refuse_role_and_stop_when_the_status_poll_returns_cf201():
    # Arrange
    clock = FakeClock()
    mock_runner = FakeRunner([_ok("pending", URL), _failure("CF201", "Your Role cannot use this command")])
    mock_clipboard = FakeClipboard([])
    target, _opens, _reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    act = lambda: target.execute()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.ROLE_NOT_ALLOWED
    assert mock_runner.methods == ["control.login", "control.login"]
    assert mock_clipboard.reads == 5
    assert clock.sleeps == [1.0, 1.0, 1.0, 1.0, 1.0]


def test_should_keep_the_code_out_of_reports_errors_and_logs_when_the_code_is_rejected(caplog):
    # Arrange
    secret = "clipboard-secret-CODE"
    caplog.set_level(logging.DEBUG)
    clock = FakeClock()
    mock_runner = FakeRunner([_ok("pending", URL), _failure("CF612", f"refused {secret}")])
    mock_clipboard = FakeClipboard(["old", secret])
    target, opens, reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    act = lambda: target.execute()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.message == CODE_REJECTED
    assert secret not in raised.value.message
    assert secret not in str(raised.value)
    assert secret not in caplog.text
    assert secret not in "".join(reports)
    assert secret not in "".join(opens)


def test_should_report_not_a_code_and_ignore_a_non_code_baseline_when_it_returns_later():
    # Arrange
    clock = FakeClock()
    mock_runner = FakeRunner([_ok("pending", URL), _ok("verified")])
    mock_clipboard = FakeClipboard(["old prose baseline", "new prose", "old prose baseline", "new-code"])
    target, _opens, reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    presenter = target.execute()

    # Assert
    assert presenter.state is LoginState.VERIFIED
    assert reports == [WAITING, NOT_A_CODE]
    assert mock_runner.methods == ["control.login", "control.login"]
    assert mock_runner.params[1] == {"action": "code", "code": "new-code"}
    assert mock_clipboard.reads == 4
    assert clock.sleeps == [1.0, 1.0, 1.0]


def test_should_never_send_the_baseline_code_again_when_the_clipboard_changes_away_and_back():
    # Arrange
    clock = FakeClock()
    mock_runner = FakeRunner([_ok("pending", URL), _ok("verified")])
    mock_clipboard = FakeClipboard(["old-code", "clipboard prose", "old-code", "new-code"])
    target, _opens, reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    presenter = target.execute()

    # Assert
    assert presenter.state is LoginState.VERIFIED
    assert mock_runner.methods == ["control.login", "control.login"]
    assert mock_runner.params[1] == {"action": "code", "code": "new-code"}
    assert reports == [WAITING, NOT_A_CODE]
    assert mock_clipboard.reads == 4
    assert clock.sleeps == [1.0, 1.0, 1.0]


def test_should_never_send_a_whitespace_variant_of_the_baseline_code_when_the_clipboard_changes():
    # Arrange
    clock = FakeClock()
    mock_runner = FakeRunner([_ok("pending", URL), _ok("verified")])
    mock_clipboard = FakeClipboard([" old-code\n", "old-code", "new-code"])
    target, _opens, reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    presenter = target.execute()

    # Assert
    assert presenter.state is LoginState.VERIFIED
    assert mock_runner.methods == ["control.login", "control.login"]
    assert mock_runner.params[1] == {"action": "code", "code": "new-code"}
    assert reports == [WAITING]
    assert mock_clipboard.reads == 3
    assert clock.sleeps == [1.0, 1.0]


def test_should_retry_an_unreadable_baseline_and_ignore_the_first_readable_value_as_baseline():
    # Arrange
    events: list[str] = []
    clock = FakeClock()
    mock_runner = FakeRunner([_ok("pending", URL), _ok("verified")])
    mock_clipboard = FakeClipboard([None, "old-code", "new-code"], events=events)
    target, opens, reports = _target(mock_runner, mock_clipboard, clock, events)

    # Act
    presenter = target.execute()

    # Assert
    assert presenter.state is LoginState.VERIFIED
    assert mock_runner.methods == ["control.login", "control.login"]
    assert mock_runner.params[1] == {"action": "code", "code": "new-code"}
    assert reports == [WAITING]
    assert opens == [URL]
    assert events[:4] == ["read", "read", f"open:{URL}", f"report:{WAITING}"]
    assert mock_clipboard.reads == 3
    assert clock.sleeps == [1.0, 1.0]


def test_should_check_status_on_the_fifth_unreadable_baseline_retry_and_stop_when_the_login_ends():
    # Arrange
    clock = FakeClock()
    mock_runner = FakeRunner([_ok("pending", URL), _ok("none")])
    mock_clipboard = FakeClipboard([None, None, None, None, None])
    target, opens, reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    presenter = target.execute()

    # Assert
    assert presenter.state is LoginState.NONE
    assert presenter.message == LOGIN_ENDED
    assert opens == []
    assert reports == []
    assert mock_runner.methods == ["control.login", "control.login"]
    assert mock_runner.params == [{"action": "start"}, {"action": "status"}]
    assert mock_clipboard.reads == 5
    assert clock.sleeps == [1.0, 1.0, 1.0, 1.0, 1.0]


def test_should_send_the_first_new_code_when_the_baseline_is_empty():
    # Arrange
    clock = FakeClock()
    mock_runner = FakeRunner([_ok("pending", URL), _ok("verified")])
    mock_clipboard = FakeClipboard(["", "new-code"])
    target, opens, reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    presenter = target.execute()

    # Assert
    assert presenter.state is LoginState.VERIFIED
    assert mock_runner.methods == ["control.login", "control.login"]
    assert mock_runner.params[1] == {"action": "code", "code": "new-code"}
    assert opens == [URL]
    assert reports == [WAITING]
    assert mock_clipboard.reads == 2
    assert clock.sleeps == [1.0]


@pytest.mark.parametrize(
    ("scenario", "raises"),
    [
        ("verified", False),
        ("unreadable-baseline", False),
        ("not-a-code", False),
        ("ended", False),
        ("error", True),
    ],
    ids=["verified", "unreadable-baseline", "not-a-code", "ended", "non-cf612-error"],
)
def test_should_keep_the_secret_and_baseline_out_of_reports_errors_and_logs_when_the_helper_finishes(
    scenario, raises, caplog, capsys
):
    # Arrange
    secret = "clipboard-secret-CODE"
    baseline = "baseline-secret-BASE"
    caplog.set_level(logging.DEBUG)
    clock = FakeClock()
    if scenario == "verified":
        mock_runner = FakeRunner([_ok("pending", URL), _ok("verified")])
        mock_clipboard = FakeClipboard([baseline, secret])
    elif scenario == "unreadable-baseline":
        mock_runner = FakeRunner([_ok("pending", URL), _ok("verified")])
        mock_clipboard = FakeClipboard([None, baseline, secret])
    elif scenario == "not-a-code":
        mock_runner = FakeRunner([_ok("pending", URL), _ok("verified")])
        mock_clipboard = FakeClipboard([baseline, f"{secret} with spaces", "new-code"])
    elif scenario == "ended":
        mock_runner = FakeRunner([_ok("pending", URL), _ok("none")])
        mock_clipboard = FakeClipboard([baseline, secret])
    else:
        mock_runner = FakeRunner([_ok("pending", URL), _failure("CF999", "Claude Code did not answer")])
        mock_clipboard = FakeClipboard([baseline, secret])
    target, opens, reports = _target(mock_runner, mock_clipboard, clock)

    # Act
    act = lambda: target.execute()

    # Assert
    if raises:
        with pytest.raises(FactoryError) as raised:
            act()
        assert secret not in str(raised.value)
        assert secret not in raised.value.message
        assert baseline not in str(raised.value)
        assert baseline not in raised.value.message
        assert URL not in str(raised.value)
        assert URL not in raised.value.message
    else:
        presenter = act()
        assert secret not in presenter.message
        assert secret not in repr(presenter)
        assert baseline not in presenter.message
        assert baseline not in repr(presenter)
        assert URL not in presenter.message
        assert URL not in repr(presenter)
    captured = capsys.readouterr()
    for value in (secret, baseline):
        assert value not in caplog.text
        assert value not in "".join(reports)
        assert value not in "".join(opens)
        assert value not in captured.out
        assert value not in captured.err
    assert URL not in caplog.text
    assert URL not in "".join(reports)
    assert URL not in captured.out + captured.err
