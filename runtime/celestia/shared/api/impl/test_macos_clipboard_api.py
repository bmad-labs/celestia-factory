import inspect
import logging
import subprocess

import pytest

from celestia.shared.api.impl.macos_clipboard_api import MacosClipboardApi
from celestia.shared.api.impl.run_fakes import FakeRun


def test_should_run_pbpaste_with_a_two_second_timeout_when_the_clipboard_is_read():
    # Arrange
    mock_run = FakeRun(lambda argv: (0, b"code\n", b""))
    target = MacosClipboardApi(mock_run)

    # Act
    result = target.read()

    # Assert
    assert result == "code\n"
    assert mock_run.argvs == [["pbpaste"]]
    assert mock_run.calls[0][1] == {
        "capture_output": True,
        "timeout": 2.0,
        "check": False,
    }


def test_should_return_the_clipboard_text_unchanged_when_pbpaste_answers():
    # Arrange
    text = "  cøde with spaces\n"
    mock_run = FakeRun(lambda argv: (0, text.encode("utf-8"), b""))
    target = MacosClipboardApi(mock_run)

    # Act
    result = target.read()

    # Assert
    assert result == text


def test_should_return_empty_text_when_pbpaste_answers_empty():
    # Arrange
    target = MacosClipboardApi(FakeRun(lambda argv: (0, b"", b"")))

    # Act
    result = target.read()

    # Assert
    assert result == ""


@pytest.mark.parametrize(
    "answer",
    [
        (1, b"clipboard-secret-CODE", b"pbpaste refused"),
        OSError("pbpaste missing"),
        subprocess.TimeoutExpired("pbpaste", 2.0),
        (0, b"\xff\xfe", b""),
    ],
    ids=["nonzero", "missing", "timeout", "invalid-utf8"],
)
def test_should_return_none_when_the_clipboard_is_unreadable(answer):
    # Arrange
    target = MacosClipboardApi(FakeRun(lambda argv: answer))

    # Act
    result = target.read()

    # Assert
    assert result is None


def test_should_keep_the_clipboard_value_out_of_logs_and_captured_output_when_read(caplog, capsys):
    # Arrange
    secret = "clipboard-secret-CODE"
    target = MacosClipboardApi(FakeRun(lambda argv: (0, secret.encode("utf-8"), b"")))
    caplog.set_level(logging.DEBUG)

    # Act
    result = target.read()
    captured = capsys.readouterr()

    # Assert
    assert result == secret
    assert secret not in caplog.text
    assert secret not in captured.out
    assert secret not in captured.err
    assert all(secret not in repr(value) for value in vars(target).values())


def test_should_default_to_subprocess_run_when_no_run_is_passed():
    # Arrange
    target = MacosClipboardApi

    # Act
    default = inspect.signature(target).parameters["run"].default

    # Assert
    assert default is subprocess.run
