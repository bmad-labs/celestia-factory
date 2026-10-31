from datetime import UTC, datetime, timedelta

from celestia.shared.api.impl.system_clock_api import SystemClockApi
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


class FakeRecords:
    """`records` answers `logged`, or raises `error` while it is set."""

    def __init__(self, logged=(), error: Exception | None = None):
        self.logged = list(logged)
        self.error = error
        self.paths = []

    def records(self, path):
        self.paths.append(path)
        if self.error is not None:
            raise self.error
        return list(self.logged)


class FakeRecord:
    """Only the fields the sleep reader reads."""

    kind = "runner.sleep"

    def __init__(self, slept_from, slept_to):
        self.fields = {
            "from": slept_from.isoformat().replace("+00:00", "Z"),
            "to": slept_to.isoformat().replace("+00:00", "Z"),
        }


def _span():
    """A moment, and one sleep of eight hours that starts an hour after it."""
    moment = datetime.now(UTC) - timedelta(hours=10)
    return moment, (moment + timedelta(hours=1), moment + timedelta(hours=9))


def test_should_skip_a_logged_sleep_when_awake_since_covers_it():
    # Arrange
    moment, sleep = _span()
    records = FakeRecords([FakeRecord(*sleep)])
    target = SystemClockApi(records)

    # Act
    result = target.awake_since(moment)

    # Assert
    assert records.paths == ["runner/sleeps.jsonl"]
    assert 7190 <= result.total_seconds <= 7210


def test_should_count_every_second_as_awake_when_the_sleep_log_does_not_read():
    # Arrange
    moment, _ = _span()
    records = FakeRecords(error=FactoryError(ErrorCode.UNKNOWN, "the log is unreadable"))
    target = SystemClockApi(records)

    # Act
    result = target.awake_since(moment)

    # Assert
    assert 35990 <= result.total_seconds <= 36010


def test_should_answer_the_wall_clock_in_utc_when_now_is_read():
    # Arrange
    target = SystemClockApi(FakeRecords())

    # Act
    result = target.now()

    # Assert
    assert result.tzinfo == UTC
