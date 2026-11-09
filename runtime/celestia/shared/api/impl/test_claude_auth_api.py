import json
import os
import pty
import signal
from datetime import timedelta
from pathlib import Path

import pytest

from celestia.shared.api.impl.claude_auth_api import (
    ClaudeAuthProcessApi,
    PtyLoginChild,
    _authorize_url,
)
from celestia.shared.api.impl.run_fakes import FakeRun
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PIN = "2.1.308"
URL = "https://claude.com/cai/oauth/authorize?state=example&code_challenge=abc"


class _UnreapedProcess:
    """A child on its exit path: `poll` has not reaped it yet, and `wait` returns its exit code."""

    pid = 424242

    def __init__(self) -> None:
        self.waits = 0

    def poll(self) -> None:
        return None

    def wait(self, timeout: float | None = None) -> int:
        self.waits += 1
        return 0


def _target(run: FakeRun) -> ClaudeAuthProcessApi:
    return ClaudeAuthProcessApi(Path("/tools"), Path("/config"), run, own_environment={"PATH": "/usr/bin"})


def test_should_read_the_login_state_when_auth_status_answers_json():
    # Arrange
    run = FakeRun(lambda argv: (0, json.dumps({"loggedIn": True, "authMethod": "oauth"}), ""))
    target = _target(run)

    # Act
    status = target.status(PIN)

    # Assert
    assert (status.logged_in, status.method) == (True, "oauth")
    assert run.argvs == [["/tools/2.1.308/claude", "auth", "status", "--json"]]
    assert run.calls[0][1]["env"]["CLAUDE_CONFIG_DIR"] == "/config"


@pytest.mark.parametrize(
    "answer",
    [(1, "", "boom"), (0, "not json", ""), (0, json.dumps({"authMethod": "oauth"}), "")],
    ids=["failed", "not-json", "no-loggedIn"],
)
def test_should_raise_cf999_when_auth_status_does_not_answer(answer):
    # Arrange
    target = _target(FakeRun(lambda argv: answer))

    # Act
    act = lambda: target.status(PIN)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN


def test_should_read_the_first_authorize_url_when_the_child_prints_it():
    # Arrange
    master, slave = pty.openpty()
    try:
        os.write(
            slave,
            b"Opening browser to sign in... If the browser didn't open, visit: " + URL.encode() + b".\n",
        )

        # Act
        url = _authorize_url(master, timedelta(seconds=1))
    finally:
        os.close(master)
        os.close(slave)

    # Assert
    assert url == URL


def test_should_read_one_clean_url_when_the_child_prints_an_osc8_link():
    # Arrange
    master, slave = pty.openpty()
    try:
        # Claude Code 2.1.308: ESC]8;;<url>BEL<url>ESC]8;;BEL
        os.write(slave, b"\x1b]8;;" + URL.encode() + b"\x07" + URL.encode() + b"\x1b]8;;\x07\n")

        # Act
        url = _authorize_url(master, timedelta(seconds=1))
    finally:
        os.close(master)
        os.close(slave)

    # Assert
    assert url == URL
    assert len(url) == len(URL)
    assert url.count("https://claude.com/cai/oauth/authorize") == 1
    assert not any(ord(char) < 0x20 for char in url)


@pytest.mark.parametrize(
    "error",
    [ProcessLookupError(3, "No such process"), PermissionError(1, "Operation not permitted")],
    ids=["gone", "exiting"],
)
def test_should_treat_a_gone_or_exiting_child_as_stopped_when_its_group_refuses_a_signal(monkeypatch, error):
    # Arrange
    process = _UnreapedProcess()
    signalled: list[tuple[int, int]] = []

    def refuse(pid: int, number: int) -> None:
        signalled.append((pid, number))
        raise error

    monkeypatch.setattr(os, "killpg", refuse)
    child = PtyLoginChild(process, os.open(os.devnull, os.O_RDWR))

    # Act
    child.stop()

    # Assert
    assert signalled == [(process.pid, signal.SIGTERM)]
    assert process.waits == 1


def test_should_read_no_url_when_the_child_prints_none():
    # Arrange
    master, slave = pty.openpty()
    try:
        os.write(slave, b"Paste code here if prompted >\n")

        # Act
        url = _authorize_url(master, timedelta(seconds=0.05))
    finally:
        os.close(master)
        os.close(slave)

    # Assert
    assert url is None
