import json
import logging
import os
import pty
import stat
from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest

from celestia.modules.auth.models.requests.login_request import LoginRequest
from celestia.modules.auth.usecases.fakes import FakeAuth
from celestia.modules.auth.usecases.login_coordinator import LoginCoordinator
from celestia.shared.api.impl.claude_auth_api import ClaudeAuthProcessApi, _authorize_url
from celestia.shared.domain.constants.timings import LOGIN_CODE_TIMEOUT
from celestia.shared.domain.enums.login_state import LoginState
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PIN = "2.1.308"
NOW = datetime(2026, 11, 9, 9, 0, tzinfo=UTC)
URL = "https://claude.com/cai/oauth/authorize?state=example"
CODE = "example-code"


class StubConfig:
    """`factory.toml` as the coordinator reads it: the pin and the login deadline."""

    def __init__(self, timeout_min: int = 10) -> None:
        self.timeout_min = timeout_min

    def load(self):
        return SimpleNamespace(
            factory=SimpleNamespace(claude_code_version=PIN, login_timeout_min=self.timeout_min)
        )


class Clock:
    def __init__(self, moment: datetime = NOW) -> None:
        self.moment = moment

    def __call__(self) -> datetime:
        return self.moment

    def advance(self, by: timedelta) -> None:
        self.moment += by


def _target(tmp_path, auth: FakeAuth | None = None, timeout_min: int = 10):
    clock = Clock()
    target = LoginCoordinator(
        StubConfig(timeout_min), auth or FakeAuth(logged_in=False), tmp_path / "registry/login.json", clock
    )
    return target, clock, tmp_path / "registry/login.json"


def test_should_answer_verified_when_claude_code_is_logged_in(tmp_path):
    # Arrange
    target, _clock, login_file = _target(tmp_path, FakeAuth(logged_in=True, method="oauth"))

    # Act
    presenter = target.read()

    # Assert
    assert (presenter.state, presenter.method, presenter.url) == (LoginState.VERIFIED, "oauth", None)
    assert not login_file.exists()


def test_should_answer_none_when_no_login_waits(tmp_path):
    # Arrange
    auth = FakeAuth(logged_in=False)
    target, _clock, _login_file = _target(tmp_path, auth)

    # Act
    presenter = target.read()

    # Assert
    assert presenter.state is LoginState.NONE
    assert auth.starts == 0


def test_should_save_the_url_and_the_deadline_when_a_login_starts(tmp_path):
    # Arrange
    target, _clock, login_file = _target(tmp_path)

    # Act
    presenter = target.execute(LoginRequest("start"))

    # Assert
    assert (presenter.state, presenter.url) == (LoginState.PENDING, URL)
    assert stat.S_IMODE(login_file.stat().st_mode) == 0o600
    document = json.loads(login_file.read_text(encoding="utf-8"))
    assert document == {
        "url": URL,
        "started_at": "2026-11-09T09:00:00Z",
        "deadline": "2026-11-09T09:10:00Z",
        "state": "pending",
    }


def test_should_keep_the_same_url_and_one_child_when_a_second_start_runs(tmp_path):
    # Arrange
    auth = FakeAuth(logged_in=False)
    target, clock, login_file = _target(tmp_path, auth)
    target.execute(LoginRequest("start"))
    first = login_file.read_text(encoding="utf-8")
    clock.advance(timedelta(minutes=1))

    # Act
    presenter = target.execute(LoginRequest("start"))

    # Assert
    assert presenter.url == URL
    assert auth.starts == 1
    assert login_file.read_text(encoding="utf-8") == first


def test_should_feed_the_code_and_clear_the_state_when_the_status_verifies(tmp_path):
    # Arrange
    auth = FakeAuth(logged_in=False)
    target, _clock, login_file = _target(tmp_path, auth)
    target.execute(LoginRequest("start"))
    auth.logged_in = True

    # Act
    presenter = target.execute(LoginRequest("code", CODE))

    # Assert
    assert presenter.state is LoginState.VERIFIED
    assert auth.child is not None
    assert auth.child.written == [CODE]
    assert auth.child.waited == [LOGIN_CODE_TIMEOUT]
    assert auth.child.stops == 1
    assert not login_file.exists()


def test_should_refuse_cf612_when_the_child_waits_longer_than_the_code_timeout(tmp_path, caplog):
    # Arrange
    auth = FakeAuth(logged_in=False)
    target, _clock, login_file = _target(tmp_path, auth)
    target.execute(LoginRequest("start"))
    assert auth.child is not None
    auth.child.ends = False

    # Act
    act = lambda: target.execute(LoginRequest("code", CODE))

    # Assert
    with caplog.at_level(logging.WARNING), pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.LOGIN_REQUIRED
    assert "did not end after the code" in caplog.text
    assert login_file.exists()


def test_should_refuse_cf612_and_keep_the_login_when_the_code_is_not_accepted(tmp_path):
    # Arrange
    auth = FakeAuth(logged_in=False)
    target, _clock, login_file = _target(tmp_path, auth)
    target.execute(LoginRequest("start"))

    # Act
    act = lambda: target.execute(LoginRequest("code", CODE))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.LOGIN_REQUIRED
    assert login_file.exists()
    assert target.read().state is LoginState.PENDING


def test_should_refuse_cf612_when_no_login_waits(tmp_path):
    # Arrange
    target, _clock, _login_file = _target(tmp_path)

    # Act
    act = lambda: target.execute(LoginRequest("code", CODE))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.LOGIN_REQUIRED


def test_should_name_the_pending_url_without_a_second_child_when_start_checks_a_waiting_login(tmp_path):
    # Arrange
    auth = FakeAuth(logged_in=False)
    target, _clock, _login_file = _target(tmp_path, auth)
    target.execute(LoginRequest("start"))

    # Act
    act = lambda: target.require_login()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.LOGIN_REQUIRED
    assert URL in raised.value.message
    assert auth.starts == 1


def test_should_stop_the_child_and_clear_the_state_when_the_deadline_passes(tmp_path):
    # Arrange
    auth = FakeAuth(logged_in=False)
    target, clock, login_file = _target(tmp_path, auth)
    target.execute(LoginRequest("start"))
    clock.advance(timedelta(minutes=10))

    # Act
    presenter = target.execute(LoginRequest("status"))

    # Assert
    assert presenter.state is LoginState.NONE
    assert auth.child is not None
    assert auth.child.stops == 1
    assert not login_file.exists()
    with pytest.raises(FactoryError) as raised:
        target.execute(LoginRequest("code", CODE))
    assert raised.value.error_code is ErrorCode.LOGIN_REQUIRED


def test_should_stop_the_child_and_clear_the_state_when_the_login_is_cancelled(tmp_path):
    # Arrange
    auth = FakeAuth(logged_in=False)
    target, _clock, login_file = _target(tmp_path, auth)
    target.execute(LoginRequest("start"))

    # Act
    presenter = target.execute(LoginRequest("cancel"))

    # Assert
    assert presenter.state is LoginState.NONE
    assert auth.child is not None
    assert auth.child.stops == 1
    assert not login_file.exists()


def test_should_refuse_cf612_naming_the_url_when_start_finds_no_login(tmp_path):
    # Arrange
    auth = FakeAuth(logged_in=False)
    target, _clock, _login_file = _target(tmp_path, auth)

    # Act
    act = lambda: target.require_login()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.LOGIN_REQUIRED
    assert URL in raised.value.message
    assert "celestia login --code <code>" in raised.value.message
    assert auth.starts == 1


def test_should_not_put_the_url_the_code_or_a_token_in_a_log_or_a_record(tmp_path, caplog):
    # Arrange
    auth = FakeAuth(logged_in=False)
    target, clock, login_file = _target(tmp_path, auth)

    # Act
    with caplog.at_level(logging.INFO):
        target.execute(LoginRequest("start"))
        target.execute(LoginRequest("status"))
        clock.advance(timedelta(minutes=10))
        target.execute(LoginRequest("status"))
        target.execute(LoginRequest("start"))
        auth.logged_in = True
        target.execute(LoginRequest("code", CODE))

    # Assert
    assert URL not in caplog.text
    assert CODE not in caplog.text
    assert "state=example" not in caplog.text
    assert not login_file.exists()
    # No Factory record holds the URL or the code either: the login left only runner state, now cleared.
    assert not (tmp_path / ".factory").exists()
    for path in tmp_path.rglob("*"):
        if path.is_file():
            assert URL not in path.read_text(errors="ignore")
            assert CODE not in path.read_text(errors="ignore")


def test_should_store_one_clean_url_and_a_short_message_when_the_child_prints_an_osc8_link(tmp_path):
    # Arrange
    master, slave = pty.openpty()
    try:
        os.write(slave, b"\x1b]8;;" + URL.encode() + b"\x07" + URL.encode() + b"\x1b]8;;\x07\n")
        clean = _authorize_url(master, timedelta(seconds=1))
    finally:
        os.close(master)
        os.close(slave)
    target, _clock, login_file = _target(tmp_path, FakeAuth(logged_in=False, url=clean))

    # Act
    act = lambda: target.require_login()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    document = json.loads(login_file.read_text(encoding="utf-8"))
    assert document["url"] == URL
    assert document["url"].count("https://claude.com/cai/oauth/authorize") == 1
    assert not any(ord(char) < 0x20 for char in document["url"])
    assert URL in raised.value.message
    assert raised.value.message.count(URL) == 1
    assert len(raised.value.message) < 400


def test_should_answer_ok_and_clear_the_state_when_the_child_ended_on_its_own(tmp_path):
    # Arrange
    tools = tmp_path / "tools" / "2.1.308"
    tools.mkdir(parents=True)
    config = tmp_path / "claude"
    config.mkdir()
    script = tools / "claude"
    # After the code, `claude auth login` makes one HTTPS token exchange before it saves the credential
    # and ends: the pause stands in for that exchange, so the test keeps the shape the real child has.
    script.write_text(
        f"""#!/bin/sh
if [ "$1 $2" = "auth status" ]; then
  if [ -f "{config}/logged-in" ]; then
    echo '{{"loggedIn": true, "authMethod": "oauth"}}'
  else
    echo '{{"loggedIn": false, "authMethod": "none"}}'
  fi
  exit 0
fi
if [ "$1 $2" = "auth login" ]; then
  echo "Sign in at {URL}"
  read code
  sleep 0.3
  touch "{config}/logged-in"
  exit 0
fi
exit 1
""",
        encoding="utf-8",
    )
    script.chmod(0o755)
    login_file = tmp_path / "registry" / "login.json"
    target = LoginCoordinator(
        StubConfig(), ClaudeAuthProcessApi(tmp_path / "tools", config), login_file, Clock()
    )
    target.execute(LoginRequest("start"))

    # Act
    presenter = target.execute(LoginRequest("code", CODE))

    # Assert
    assert presenter.state is LoginState.VERIFIED
    assert not login_file.exists()
    assert target.read().state is LoginState.VERIFIED
