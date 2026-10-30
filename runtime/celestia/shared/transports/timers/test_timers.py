import asyncio
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta

from celestia.shared.transports.timers.timers import Timer, TimerEntry
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)


class FakeHealth:
    def __init__(self):
        self.open = {}

    def problems(self):
        return list(self.open.values())

    def add(self, key, message, now):
        self.open[key] = message

    def remove(self, key):
        self.open.pop(key, None)


class Flaky:
    """Fails with CF503 while `failing` is true."""

    def __init__(self):
        self.failing = True
        self.runs = 0

    def __call__(self):
        self.runs += 1
        if self.failing:
            raise FactoryError(ErrorCode.PUSH_REJECTED, "rebase onto origin/factory/state stopped")


def test_should_open_health_problem_when_entry_fails_three_runs_in_a_row():
    # Arrange
    mock_health = FakeHealth()
    target = Timer(
        timedelta(seconds=60), [TimerEntry("publishing.loop", Flaky())], None, mock_health, lambda: NOW
    )

    # Act
    target.fire()
    target.fire()
    opened_after_two = dict(mock_health.open)
    target.fire()

    # Assert
    assert opened_after_two == {}
    assert mock_health.open == {
        "timer:publishing.loop": (
            "publishing.loop failed 3 times in a row: CF503 rebase onto origin/factory/state stopped"
        )
    }


def test_should_close_health_problem_and_run_later_entries_when_entry_recovers():
    # Arrange
    mock_health = FakeHealth()
    flaky = Flaky()
    later = Flaky()
    later.failing = False
    target = Timer(
        timedelta(seconds=60),
        [TimerEntry("publishing.loop", flaky), TimerEntry("clocks.loop", later)],
        None,
        mock_health,
        lambda: NOW,
    )
    for _ in range(3):
        target.fire()
    flaky.failing = False

    # Act
    target.fire()

    # Assert
    assert mock_health.open == {}
    assert later.runs == 4


def test_should_close_problem_left_by_earlier_runner_when_entry_succeeds():
    # Arrange
    mock_health = FakeHealth()
    mock_health.open["timer:publishing.loop"] = "publishing.loop failed 3 times in a row: CF503"
    entry = Flaky()
    entry.failing = False
    target = Timer(
        timedelta(seconds=60), [TimerEntry("publishing.loop", entry)], None, mock_health, lambda: NOW
    )

    # Act
    target.fire()

    # Assert
    assert mock_health.open == {}


def test_should_keep_running_entries_when_health_file_cannot_be_written():
    # Arrange
    class BrokenHealth(FakeHealth):
        def add(self, key, message, now):
            raise OSError("disk full")

    entry = Flaky()
    target = Timer(
        timedelta(seconds=60), [TimerEntry("publishing.loop", entry)], None, BrokenHealth(), lambda: NOW
    )

    # Act
    for _ in range(4):
        target.fire()

    # Assert
    assert entry.runs == 4


async def _runs_after(timer, entry, wanted_runs, deadline_seconds):
    """Run the timer until `entry` ran `wanted_runs` times or the deadline passes; return the runs seen."""
    task = asyncio.create_task(timer.run_forever())
    loop = asyncio.get_running_loop()
    deadline = loop.time() + deadline_seconds
    while entry.runs < wanted_runs and loop.time() < deadline:
        await asyncio.sleep(0.005)
    task.cancel()
    return entry.runs


def test_should_wait_one_interval_before_first_run_when_timer_starts():
    # Arrange
    entry = Flaky()
    entry.failing = False
    executor = ThreadPoolExecutor(max_workers=1)
    target = Timer(timedelta(seconds=30), [TimerEntry("publishing.loop", entry)], executor, FakeHealth())

    # Act
    runs = asyncio.run(_runs_after(target, entry, 1, 0.1))
    executor.shutdown()

    # Assert
    assert runs == 0


def test_should_run_entries_again_after_interval_when_timer_runs():
    # Arrange
    entry = Flaky()
    entry.failing = False
    executor = ThreadPoolExecutor(max_workers=1)
    target = Timer(timedelta(milliseconds=10), [TimerEntry("sessions.tick", entry)], executor, FakeHealth())

    # Act
    runs = asyncio.run(_runs_after(target, entry, 3, 5))
    executor.shutdown()

    # Assert
    assert runs >= 3, "the timer did not run its entry 3 times within 5 s"
