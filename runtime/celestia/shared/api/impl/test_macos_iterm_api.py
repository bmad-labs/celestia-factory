import inspect
import subprocess
from pathlib import Path

import pytest

from celestia.shared.api.impl.macos_iterm_api import MacosItermApi
from celestia.shared.api.impl.run_fakes import FakeRun

ATTACH = "tmux -L celestia -CC attach -d -t factory"


def test_should_look_for_the_app_where_macos_installs_it_when_no_app_is_passed():
    # Arrange
    target = MacosItermApi

    # Act
    default = inspect.signature(target).parameters["app"].default

    # Assert
    assert default == Path("/Applications/iTerm.app")


@pytest.fixture
def iterm_app(tmp_path):
    app = tmp_path / "iTerm.app"
    app.mkdir()
    return app


def test_should_run_osascript_with_the_create_window_script_when_iterm2_is_installed(iterm_app):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "", ""))
    target = MacosItermApi(iterm_app, mock_run)

    # Act
    result = target.open_window(ATTACH)

    # Assert
    assert result is None
    assert mock_run.argvs == [
        [
            "osascript",
            "-e",
            (
                'tell application "iTerm2" to create window with default profile command '
                "\"sh -lc 'tmux -L celestia -CC attach -d -t factory'\""
            ),
        ]
    ]
    assert mock_run.calls[0][1]["timeout"] == 60


def test_should_run_the_command_through_a_login_shell_when_the_window_opens(iterm_app):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "", ""))
    target = MacosItermApi(iterm_app, mock_run)

    # Act
    target.open_window(ATTACH)

    # Assert
    assert 'command "sh -lc ' in mock_run.argvs[0][2]
    assert "sh -lc tmux" not in mock_run.argvs[0][2]


def test_should_answer_not_installed_without_osascript_when_the_app_is_missing(tmp_path):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "", ""))
    target = MacosItermApi(tmp_path / "iTerm.app", mock_run)

    # Act
    result = target.open_window(ATTACH)

    # Assert
    assert result == "iTerm2 is not installed"
    assert mock_run.calls == []


@pytest.mark.parametrize(
    ("answer", "reason"),
    [
        (
            (1, "", "36:120: execution error: Not authorized to send Apple events to iTerm2. (-1743)\n"),
            "36:120: execution error: Not authorized to send Apple events to iTerm2. (-1743)",
        ),
        ((1, "", ""), "osascript exited with 1"),
        (subprocess.TimeoutExpired("osascript", 60), "osascript did not answer within 60 s"),
        (FileNotFoundError("osascript"), "osascript did not run: osascript"),
    ],
    ids=["refused", "silent-failure", "timeout", "missing"],
)
def test_should_answer_the_reason_when_osascript_fails(iterm_app, answer, reason):
    # Arrange
    target = MacosItermApi(iterm_app, FakeRun(lambda argv: answer))

    # Act
    result = target.open_window(ATTACH)

    # Assert
    assert result == reason


def test_should_escape_quotes_and_backslashes_when_the_command_holds_them(iterm_app):
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "", ""))
    target = MacosItermApi(iterm_app, mock_run)

    # Act
    target.open_window('echo "a\\b"')

    # Assert
    assert mock_run.argvs[0][2].endswith('command "sh -lc \'echo \\"a\\\\b\\"\'"')
