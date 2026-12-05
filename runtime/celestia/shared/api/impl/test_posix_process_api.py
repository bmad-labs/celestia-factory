import subprocess
import time

import pytest

from celestia.shared.api.impl.posix_process_api import PosixProcessApi, _elapsed_seconds
from celestia.shared.api.impl.run_fakes import FakeRun
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PS_TABLE = "  100     1 10:00:00\n  300   100 02:00:00\n  200   100 01:00:00\n  400     1 00:10:00\n"


def _sleeping_child() -> subprocess.Popen:
    return subprocess.Popen(["sleep", "30"])


def test_should_list_each_direct_child_when_ps_prints_the_table():
    # Arrange
    target = PosixProcessApi(FakeRun(lambda argv: (0, PS_TABLE, "")))

    # Act
    result = target.children(100)

    # Assert
    assert result == [300, 200]


def test_should_list_the_oldest_child_first_when_elapsed_time_disagrees_with_pid_order():
    # Arrange
    table = "  200   100 01:00:00\n  300   100 02:00:00\n"
    target = PosixProcessApi(FakeRun(lambda argv: (0, table, "")))

    # Act
    result = target.children(100)

    # Assert
    assert result == [300, 200]


def test_should_read_a_days_elapsed_time_without_a_locale():
    # Arrange
    target = _elapsed_seconds

    # Act
    seconds = target("1-02:03:04")

    # Assert
    assert seconds == 93784


def test_should_answer_the_elapsed_seconds_when_ps_prints_the_age():
    # Arrange
    target = PosixProcessApi(FakeRun(lambda argv: (0, "06:30\n", "")))

    # Act
    result = target.age_seconds(9001)

    # Assert
    assert result == 390


def test_should_answer_nothing_when_the_child_age_does_not_read():
    # Arrange
    target = PosixProcessApi(FakeRun(lambda argv: (1, "", "ps: 9001: No such process")))

    # Act
    result = target.age_seconds(9001)

    # Assert
    assert result is None


def test_should_raise_cf999_when_ps_fails():
    # Arrange
    target = PosixProcessApi(FakeRun(lambda argv: subprocess.CalledProcessError(1, argv, "", "ps: no such")))

    # Act
    act = lambda: target.children(100)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN


def test_should_end_a_live_process_when_terminate_runs():
    # Arrange
    child = _sleeping_child()
    target = PosixProcessApi()

    # Act
    target.terminate(child.pid)
    code = child.wait(timeout=10)

    # Assert
    assert code == -15


def test_should_kill_a_live_process_at_once_when_kill_runs():
    # Arrange
    child = _sleeping_child()
    target = PosixProcessApi()

    # Act
    target.kill(child.pid)
    code = child.wait(timeout=10)

    # Assert
    assert code == -9


@pytest.mark.parametrize("signal_name", ["terminate", "kill"])
def test_should_ignore_a_pid_that_already_exited_when_a_signal_runs(signal_name):
    # Arrange
    child = subprocess.Popen(["true"])
    child.wait(timeout=10)
    time.sleep(0.01)
    target = PosixProcessApi()

    # Act
    act = lambda: getattr(target, signal_name)(child.pid)

    # Assert
    assert act() is None


def test_should_answer_whole_megabytes_when_ps_prints_the_rss_in_kilobytes():
    # Arrange
    target = PosixProcessApi(FakeRun(lambda argv: (0, " 6291456\n", "")))

    # Act
    result = target.rss_mb(48211)

    # Assert
    assert result == 6144


def test_should_answer_alive_when_ps_lists_the_pid():
    # Arrange
    target = PosixProcessApi(FakeRun(lambda argv: (0, "48211\n", "")))

    # Act
    result = target.pid_alive(48211)

    # Assert
    assert result is True


def test_should_answer_gone_when_ps_says_there_is_no_such_process():
    # Arrange
    target = PosixProcessApi(FakeRun(lambda argv: (1, "", "ps: 48211: No such process")))

    # Act
    result = target.pid_alive(48211)

    # Assert
    assert result is False


@pytest.mark.parametrize(
    "answer",
    [subprocess.TimeoutExpired(["ps"], 5), OSError("ps is missing")],
)
def test_should_answer_unreadable_when_ps_itself_fails(answer):
    # Arrange
    target = PosixProcessApi(FakeRun(lambda argv: answer))

    # Act
    result = target.pid_alive(48211)

    # Assert
    assert result is None


def test_should_answer_nothing_when_the_pid_is_gone():
    # Arrange
    target = PosixProcessApi(FakeRun(lambda argv: (1, "", "ps: 48211: No such process")))

    # Act
    result = target.rss_mb(48211)

    # Assert
    assert result is None
