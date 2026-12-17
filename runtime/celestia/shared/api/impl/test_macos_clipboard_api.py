import logging
import subprocess

import pytest

from celestia.shared.api.impl.macos_clipboard_api import MacosClipboardApi
from celestia.shared.api.impl.run_fakes import FakeRun


def test_should_run_pbpaste_with_a_two_second_timeout_when_the_clipboard_is_read():
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "code\n", ""))
    target = MacosClipboardApi(mock_run)

    # Act
    result = target.read()

    # Assert
    assert result == "code\n"
    assert mock_run.argvs == [["pbpaste"]]
    assert mock_run.calls[0][1] == {
        "capture_output": True,
        "encoding": "utf-8",
        "errors": "replace",
        "timeout": 2.0,
        "check": False,
    }


def test_should_return_the_clipboard_text_unchanged_when_pbpaste_answers():
    # Arrange
    text = "  example code with spaces\n"
    mock_run = FakeRun(lambda argv: (0, text, ""))
    target = MacosClipboardApi(mock_run)

    # Act
    result = target.read()

    # Assert
    assert result == text


@pytest.mark.parametrize(
    "answer",
    [
        (0, "", ""),
        (1, "clipboard-secret-CODE", "pbpaste refused"),
        OSError("pbpaste missing"),
        subprocess.TimeoutExpired("pbpaste", 2.0),
    ],
    ids=["empty", "nonzero", "missing", "timeout"],
)
def test_should_return_none_when_the_clipboard_is_empty_or_unreadable(answer):
    # Arrange
    target = MacosClipboardApi(FakeRun(lambda argv: answer))

    # Act
    result = target.read()

    # Assert
    assert result is None


def test_should_keep_the_clipboard_value_out_of_logs_and_captured_output_when_read(caplog, capsys):
    # Arrange
    secret = "clipboard-secret-CODE"
    target = MacosClipboardApi(FakeRun(lambda argv: (0, secret, "")))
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
