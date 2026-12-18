import json
import os
import pty
import signal
import subprocess
import threading
import tty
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
        self.exit_code: int | None = None

    def poll(self) -> int | None:
        return self.exit_code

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


def test_should_read_the_whole_url_when_the_child_prints_it_in_two_writes():
    # Arrange
    master, slave = pty.openpty()
    first, second = URL[:50], URL[50:]
    rest = threading.Timer(0.3, lambda: os.write(slave, second.encode() + b"\n"))
    try:
        os.write(slave, b"Sign in: " + first.encode())
        rest.start()

        # Act
        url = _authorize_url(master, timedelta(seconds=3))
    finally:
        rest.join()
        os.close(master)
        os.close(slave)

    # Assert
    assert url == URL


def test_should_read_the_url_when_nothing_follows_it_before_the_wait_runs_out():
    # Arrange
    master, slave = pty.openpty()
    try:
        os.write(slave, URL.encode())

        # Act
        url = _authorize_url(master, timedelta(seconds=0.5))
    finally:
        os.close(master)
        os.close(slave)

    # Assert
    assert url == URL


def test_should_write_the_code_with_a_carriage_return_when_the_child_reads_it():
    # Arrange
    master, slave = pty.openpty()
    tty.setraw(slave)
    child = PtyLoginChild(_UnreapedProcess(), master)

    # Act
    child.write("example-code\n")

    # Assert
    assert os.read(slave, 64) == b"example-code\r"
    os.close(slave)
    os.close(master)


def test_should_return_what_the_child_printed_when_its_output_is_read():
    # Arrange
    master, slave = pty.openpty()
    os.write(slave, b"first\r\nError: invalid code\r\n")
    child = PtyLoginChild(_UnreapedProcess(), master)

    # Act
    text = child.output()

    # Assert
    assert "Error: invalid code" in text
    assert child.output() == ""
    os.close(slave)
    os.close(master)


def test_should_report_a_running_child_until_its_process_has_an_exit_code():
    # Arrange
    process = _UnreapedProcess()
    child = PtyLoginChild(process, os.open(os.devnull, os.O_RDWR))

    # Act
    running = child.is_running()
    process.exit_code = 1
    ended = child.is_running()

    # Assert
    assert (running, ended) == (True, False)


def test_should_return_what_the_child_printed_when_it_ended_before_the_output_was_read():
    # Arrange
    master, slave = pty.openpty()
    process = subprocess.Popen(
        ["/bin/sh", "-c", "read code; echo 'Error: invalid code'; exit 1"],
        stdin=slave,
        stdout=slave,
        stderr=slave,
        start_new_session=True,
    )
    os.close(slave)
    child = PtyLoginChild(process, master)
    child.write("example-code")

    # Act
    ended = child.wait_for_end(timedelta(seconds=5))
    text = child.output()

    # Assert
    assert ended is True
    assert "Error: invalid code" in text
    child.stop()


def test_should_keep_only_the_tail_of_the_output_when_a_child_prints_more_than_the_limit():
    # Arrange
    master, slave = pty.openpty()
    process = subprocess.Popen(
        [
            "/bin/sh",
            "-c",
            "i=0; while [ $i -lt 4000 ]; do echo line-$i-xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx; i=$((i+1)); done",
        ],
        stdin=slave,
        stdout=slave,
        stderr=slave,
        start_new_session=True,
    )
    os.close(slave)
    child = PtyLoginChild(process, master)

    # Act
    ended = child.wait_for_end(timedelta(seconds=10))
    text = child.output()

    # Assert
    assert ended is True
    assert "line-3999-" in text
    assert len(text) <= 16384
    child.stop()


def test_should_refuse_a_url_when_the_child_ended_right_after_printing_it(tmp_path):
    # Arrange
    tools = tmp_path / "tools" / PIN
    tools.mkdir(parents=True)
    script = tools / "claude"
    script.write_text(f"#!/bin/sh\nprintf '%s\\n' '{URL}'\n", encoding="utf-8")
    script.chmod(0o755)
    target = ClaudeAuthProcessApi(
        tmp_path / "tools", tmp_path / "claude", own_environment={"PATH": "/usr/bin:/bin"}
    )

    # Act
    act = lambda: target.start_login(PIN, timedelta(minutes=10))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN
