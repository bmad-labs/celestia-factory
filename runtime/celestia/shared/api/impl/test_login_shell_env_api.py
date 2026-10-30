import subprocess

import pytest

from celestia.shared.api.impl.login_shell_env_api import LoginShellEnvApi
from celestia.shared.api.impl.run_fakes import FakeRun

OWN = {"SHELL": "/bin/fish", "PATH": "/usr/bin"}


def test_should_parse_the_env_after_the_sentinel_and_capture_once_when_the_shell_answers():
    # Arrange
    output = "Welcome!\n\0celestia-env\0PATH=/opt/homebrew/bin:/usr/bin\0NOTE=a\nb=c\0EMPTY=\0"
    mock_run = FakeRun(lambda argv: (0, output, ""))
    target = LoginShellEnvApi(OWN, mock_run)

    # Act
    result = [target.environment(), target.environment()]

    # Assert
    expected = {"PATH": "/opt/homebrew/bin:/usr/bin", "NOTE": "a\nb=c", "EMPTY": ""}
    assert result == [expected, expected]
    assert mock_run.argvs == [["/bin/fish", "-lic", r"printf '\0celestia-env\0'; env -0"]]
    assert mock_run.calls[0][1]["timeout"] == 10


def test_should_use_zsh_when_shell_is_not_set():
    # Arrange
    mock_run = FakeRun(lambda argv: (0, "\0celestia-env\0A=1\0", ""))
    target = LoginShellEnvApi({}, mock_run)

    # Act
    target.environment()

    # Assert
    assert mock_run.argvs[0][0] == "/bin/zsh"


@pytest.mark.parametrize(
    "answer",
    [
        subprocess.TimeoutExpired("zsh", 10),
        FileNotFoundError("zsh"),
        (1, "", "bad rc"),
        (0, "no sentinel", ""),
    ],
    ids=["timeout", "missing", "exit-1", "no-sentinel"],
)
def test_should_give_and_keep_the_runner_env_when_the_shell_fails(answer):
    # Arrange
    mock_run = FakeRun(lambda argv: answer)
    target = LoginShellEnvApi(OWN, mock_run)

    # Act
    result = [target.environment(), target.environment()]

    # Assert
    assert result == [OWN, OWN]
    assert len(mock_run.calls) == 1
