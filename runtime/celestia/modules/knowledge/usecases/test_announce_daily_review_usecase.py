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
from celestia.shared.domain.types.github_objects import OpenPull
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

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


class FakeGitHub:
    """The open PRs, or the error the read raises."""

    def __init__(self, pulls=(), error=None) -> None:
        self.pulls = pulls
        self.error = error
        self.reads = 0

    def open_pulls(self):
        self.reads += 1
        if self.error is not None:
            raise self.error
        return self.pulls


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


def _target(tmp_path, moment: datetime = NOW, github=None):
    store = records(tmp_path, NOW)
    bus = FakeBus()
    target = AnnounceDailyReviewUseCase(store, bus, github or FakeGitHub(), Clock(moment).now)
    return target, store, bus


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
    target = AnnounceDailyReviewUseCase(store, bus, FakeGitHub(), clock.now)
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
    target = AnnounceDailyReviewUseCase(RefusedStore(store), bus, FakeGitHub(), Clock(NOW).now)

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
    target = AnnounceDailyReviewUseCase(store, FakeBus(), FakeGitHub(), lambda: moment)

    # Act
    target.execute()

    # Assert
    [item] = _items(store)
    assert moment.astimezone().date().isoformat() == "2026-11-03"
    assert item.request_id == "runner:daily-review:2026-11-03"


def test_should_list_the_open_shared_prs_in_the_item_when_the_day_starts(tmp_path):
    # Arrange
    pulls = (
        OpenPull(12, "plan/login", by_factory=True),
        OpenPull(14, "proposal/2026-12-30", by_factory=True),
        OpenPull(15, "story/1-1-login", by_factory=True),
    )
    target, store, _ = _target(tmp_path, github=FakeGitHub(pulls))

    # Act
    target.execute()

    # Assert
    [item] = _items(store)
    detail = item.fields["detail"]
    assert "PR #12 on `plan/login`" in detail and "PR #14 on `proposal/2026-12-30`" in detail
    assert "#15" not in detail


def test_should_add_no_text_when_no_shared_pr_is_open(tmp_path):
    # Arrange
    target, store, _ = _target(tmp_path)

    # Act
    target.execute()

    # Assert
    [item] = _items(store)
    assert "detail" not in item.fields


def test_should_write_the_item_without_the_list_when_github_does_not_answer(tmp_path):
    # Arrange
    failure = FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "no answer")
    target, store, bus = _target(tmp_path, github=FakeGitHub(error=failure))

    # Act
    target.execute()

    # Assert
    [item] = _items(store)
    assert "detail" not in item.fields
    assert len(bus.commands) == 1


def test_should_read_github_only_once_a_day_when_the_loop_repeats(tmp_path):
    # Arrange
    github = FakeGitHub()
    target, _, _ = _target(tmp_path, github=github)

    # Act
    target.execute()
    target.execute()

    # Assert
    assert github.reads == 1
