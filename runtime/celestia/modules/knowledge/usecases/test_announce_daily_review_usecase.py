"""Story 7.3: the first loop of a day writes one `daily-review` item and wakes the Operations Director.

`epics.md:1844-1845` gives the runner one job: one item a day, and one wake. The report and its contents
are the Operations Director's work, not the runner's, so these tests read the inbox, the request id and
the bus, and nothing else.
"""

import time
from datetime import UTC, datetime, timedelta

import pytest

from celestia.modules.knowledge.usecases.announce_daily_review_usecase import (
    AnnounceDailyReviewUseCase,
)
from celestia.modules.knowledge.usecases.fakes import NOW, records
from celestia.shared.domain.rules.daily_review import daily_request_id, report_page
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.domain.rules.wiki import FACTORY_FOLDER

TODAY = NOW.astimezone().date().isoformat()
NEXT_DAY = (NOW + timedelta(days=1)).astimezone().date().isoformat()
OPERATIONS_DIRECTOR = "operations-director"


@pytest.fixture
def utc_plus_fourteen(monkeypatch):
    """The test machine at UTC+14, where a UTC evening is already the next local day."""
    monkeypatch.setenv("TZ", "Pacific/Kiritimati")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


class Clock:
    """A clock the test moves, so one day can follow another."""

    def __init__(self, moment: datetime) -> None:
        self.moment = moment

    def now(self) -> datetime:
        return self.moment


class FakeBus:
    def __init__(self) -> None:
        self.commands = []

    def execute(self, command) -> None:
        self.commands.append(command)


class RefusedStore:
    """The real store with an append that fails, as a disk fault does."""

    def __init__(self, store) -> None:
        self._store = store

    def find_by_request_id(self, path, request_id):
        return self._store.find_by_request_id(path, request_id)

    def append(self, path, record):
        raise OSError("the disk did not take the write")


def _target(tmp_path, moment: datetime = NOW):
    store = records(tmp_path, NOW)
    bus = FakeBus()
    return AnnounceDailyReviewUseCase(store, bus, Clock(moment).now), store, bus


def _items(store):
    return store.records(inbox_log(OPERATIONS_DIRECTOR))


def test_should_write_one_daily_review_notice_when_the_day_has_none(tmp_path):
    # Arrange
    target, store, _ = _target(tmp_path)

    # Act
    target.execute()

    # Assert
    [item] = _items(store)
    assert item.fields["item"] == "daily-review"
    assert item.fields["to"] == OPERATIONS_DIRECTOR
    assert item.request_id == daily_request_id(TODAY)


def test_should_wake_the_operations_director_when_the_notice_is_written(tmp_path):
    # Arrange
    target, _, bus = _target(tmp_path)

    # Act
    target.execute()

    # Assert
    assert [(command.agent_id, command.item) for command in bus.commands] == [
        (OPERATIONS_DIRECTOR, "daily-review")
    ]


def test_should_write_no_second_notice_when_the_same_day_runs_again(tmp_path):
    # Arrange
    target, store, bus = _target(tmp_path)
    target.execute()

    # Act
    target.execute()

    # Assert
    assert len(_items(store)) == 1
    assert len(bus.commands) == 1


def test_should_write_a_new_notice_on_the_next_day_when_the_first_loop_runs(tmp_path):
    # Arrange
    clock = Clock(NOW)
    store = records(tmp_path, NOW)
    bus = FakeBus()
    target = AnnounceDailyReviewUseCase(store, bus, clock.now)
    target.execute()

    # Act
    clock.moment = NOW + timedelta(days=1)
    target.execute()

    # Assert
    assert [item.request_id for item in _items(store)] == [
        daily_request_id(TODAY),
        daily_request_id(NEXT_DAY),
    ]
    assert len(bus.commands) == 2


def test_should_wake_nothing_when_the_notice_cannot_be_written(tmp_path):
    # Arrange
    store = records(tmp_path, NOW)
    bus = FakeBus()
    target = AnnounceDailyReviewUseCase(RefusedStore(store), bus, Clock(NOW).now)

    # Act
    target.execute()

    # Assert
    assert bus.commands == []
    assert _items(store) == []


def test_should_name_the_report_page_in_the_daily_review_notice(tmp_path):
    # Arrange
    target, store, _ = _target(tmp_path)

    # Act
    target.execute()

    # Assert
    [item] = _items(store)
    assert report_page(TODAY) == f"reports/{TODAY}.md"
    assert report_page(TODAY) in item.fields["summary"]
    assert TODAY in item.fields["summary"]
    assert item.fields["ref"] == FACTORY_FOLDER


def test_should_key_the_daily_review_on_the_local_day_when_utc_is_still_yesterday(
    tmp_path, utc_plus_fourteen
):
    # Arrange
    store = records(tmp_path, NOW)
    moment = datetime(2026, 11, 2, 23, 30, tzinfo=UTC)
    target = AnnounceDailyReviewUseCase(store, FakeBus(), lambda: moment)

    # Act
    target.execute()

    # Assert
    [item] = _items(store)
    assert moment.astimezone().date().isoformat() == "2026-11-03"
    assert item.request_id == "runner:daily-review:2026-11-03"
