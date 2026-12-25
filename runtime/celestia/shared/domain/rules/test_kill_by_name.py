import pytest

from celestia.shared.domain.rules.kill_by_name import kills_by_name


@pytest.mark.parametrize(
    "command",
    [
        'pkill -f "find / -type d -path" -u "$USER"',
        "killall node",
        "/usr/bin/pkill node",
        "sudo pkill node",
        "ls; pkill node",
        "make test || killall node",
        "(sleep 1); pkill node",
        "if pkill node; then echo gone; fi",
        "bash -c 'pkill node'",
        "echo start\npkill node",
        "echo $(pkill node)",
    ],
)
def test_should_name_a_stop_by_name_when_a_command_of_the_line_runs_one(command):
    # Arrange
    target = kills_by_name

    # Act
    found = target(command)

    # Assert
    assert found is True


@pytest.mark.parametrize(
    "command",
    [
        "kill 4321",
        "pgrep -u me -f 'npm test'",
        "grep -rn pkill src",
        "echo 'never use killall here'",
        "git commit -m 'refuse pkill'",
        "cat <<'EOF'\npkill node\nEOF",
        "man pkill",
        "",
    ],
)
def test_should_let_the_command_pass_when_it_only_names_the_word_or_stops_one_pid(command):
    # Arrange
    target = kills_by_name

    # Act
    found = target(command)

    # Assert
    assert found is False
