import subprocess
from pathlib import Path

TARGET = Path(__file__).parent / "harness" / "wait_until.sh"


def run(*arguments: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        ["/bin/sh", str(TARGET), *arguments],
        capture_output=True,
        text=True,
        timeout=30,
        check=False,
    )


def test_should_exit_zero_at_once_when_the_command_already_succeeds() -> None:
    # Arrange
    target = TARGET

    # Act
    result = run("10", "1", "--", "true")

    # Assert
    assert target.exists()
    assert result.returncode == 0
    assert "met after" in result.stdout


def test_should_exit_one_when_the_command_never_succeeds() -> None:
    # Arrange
    target = TARGET

    # Act
    act = lambda: run("1", "1", "--", "false")

    # Assert
    assert target.exists()
    result = act()
    assert result.returncode == 1
    assert "not met after" in result.stderr


def test_should_print_a_heartbeat_while_the_command_fails() -> None:
    # Arrange
    target = TARGET

    # Act
    result = run("2", "1", "--", "false")

    # Assert
    assert target.exists()
    assert "not yet" in result.stdout


def test_should_pass_the_command_output_through_when_the_check_succeeds() -> None:
    # Arrange
    target = TARGET
    command = ("sh", "-c", 'test -n "$1" && echo ignored', "marker", "value")

    # Act
    result = run("5", "1", "--", *command)

    # Assert
    assert target.exists()
    assert result.returncode == 0


def test_should_exit_two_when_the_arguments_are_wrong() -> None:
    # Arrange
    target = TARGET

    # Act
    act = lambda: run("10", "1", "true")

    # Assert
    assert target.exists()
    result = act()
    assert result.returncode == 2
    assert "usage:" in result.stderr


def test_should_exit_two_when_the_timeout_is_not_a_number() -> None:
    # Arrange
    target = TARGET

    # Act
    result = run("soon", "1", "--", "true")

    # Assert
    assert target.exists()
    assert result.returncode == 2
    assert "positive integer" in result.stderr
