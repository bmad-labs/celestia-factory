import subprocess
from pathlib import Path

import pytest

from celestia.shared.api.impl.claude_cli_process_api import ClaudeCliProcessApi

TOOLS = Path("/Users/u/.celestia/tools/claude")


class FakeRun:
    def __init__(self, answer):
        self.answer = answer
        self.calls = []

    def __call__(self, argv, **options):
        self.calls.append((argv, options))
        if isinstance(self.answer, BaseException):
            raise self.answer
        return subprocess.CompletedProcess(argv, *self.answer)


def test_should_run_the_pinned_install_and_return_its_version_when_it_answers():
    # Arrange
    mock_run = FakeRun((0, "2.1.308 (Claude Code)\n", ""))
    target = ClaudeCliProcessApi(TOOLS, mock_run)

    # Act
    result = target.version("2.1.308")

    # Assert
    assert result == "2.1.308"
    [(argv, options)] = mock_run.calls
    assert argv == ["/Users/u/.celestia/tools/claude/2.1.308/claude", "--version"]
    assert options["timeout"] == 10


@pytest.mark.parametrize(
    "answer",
    [
        FileNotFoundError("no claude"),
        PermissionError("not executable"),
        subprocess.TimeoutExpired("claude", 10),
        (1, "", "error"),
        (0, "", ""),
    ],
    ids=["missing", "not-executable", "timeout", "exit-1", "no-output"],
)
def test_should_return_none_when_the_install_does_not_report_a_version(answer):
    # Arrange
    target = ClaudeCliProcessApi(TOOLS, FakeRun(answer))

    # Act
    result = target.version("2.1.308")

    # Assert
    assert result is None
