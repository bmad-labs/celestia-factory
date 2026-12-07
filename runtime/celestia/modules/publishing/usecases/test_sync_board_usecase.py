from dataclasses import dataclass, field
from datetime import UTC, datetime
from types import SimpleNamespace

from celestia.modules.publishing.commands.sync_board_command import SyncBoardCommand
from celestia.modules.publishing.usecases.sync_board_usecase import SyncBoardUseCase
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.entities.record import Record

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
MERGED = datetime(2026, 11, 2, 8, 48, 0, tzinfo=UTC)
SYNCED = "2026-11-02T08:50:00Z"
STALE = "2026-11-02T08:40:00Z"
OWNER = "tannt"
PROJECT = 3


@dataclass
class FakeSnapshots:
    document: dict | None = None

    def read(self, name):
        return None if self.document is None else dict(self.document)


@dataclass
class FakeRecords:
    """`records(path)`, the one method the use case reads."""

    entries: list = field(default_factory=list)

    def records(self, path):
        return list(self.entries)


@dataclass
class FakeConfig:
    owner: str = OWNER
    project: int = PROJECT
    board_owner: str | None = None

    def load(self):
        return SimpleNamespace(
            factory=SimpleNamespace(
                user_github_login=self.owner, board_owner=self.board_owner, board_project_number=self.project
            )
        )


@dataclass
class FakeHealth:
    """The open problems by key, as the runner's health file holds them."""

    open: dict = field(default_factory=dict)

    def add(self, key, message, now):
        self.open[key] = message

    def remove(self, key):
        self.open.pop(key, None)

    def problems(self):
        return list(self.open)


def _cache(**changes) -> dict:
    document = {"owner": OWNER, "project_number": PROJECT, "synced_at": SYNCED}
    document.update(changes)
    return document


def _merged_record(when: datetime = MERGED, action: str = "merge") -> Record:
    return Record.create("runner", "request.done", "runner:request-done:1", {"action": action}, when)


def _target(snapshots, entries, sent, config=None, health=None) -> SyncBoardUseCase:
    bus = CommandBus()
    bus.register(SyncBoardCommand, lambda command: sent.append(command))
    return SyncBoardUseCase(
        FakeRecords(entries), snapshots, config or FakeConfig(), health or FakeHealth(), bus
    )


def test_should_send_one_sync_when_the_cache_is_older_than_the_last_plan_merge():
    # Arrange
    snapshots = FakeSnapshots(_cache(synced_at=STALE))
    sent = []
    target = _target(snapshots, [_merged_record()], sent)

    # Act
    target.execute()

    # Assert
    assert sent == [SyncBoardCommand()]


def test_should_run_no_sync_and_clear_the_problem_when_board_project_number_is_zero():
    # Arrange
    snapshots = FakeSnapshots(_cache(synced_at=STALE))
    sent = []
    health = FakeHealth({"board:sync": "an earlier refusal"})
    target = _target(snapshots, [_merged_record()], sent, config=FakeConfig(project=0), health=health)

    # Act
    result = target.execute()

    # Assert
    assert sent == []
    assert result.action == "board-off"
    assert health.problems() == []


def test_should_send_no_sync_when_the_board_is_fresh():
    # Arrange
    snapshots = FakeSnapshots(_cache())
    sent = []
    target = _target(snapshots, [_merged_record()], sent)

    # Act
    target.execute()

    # Assert
    assert sent == []


def test_should_send_one_sync_when_the_board_has_no_cache():
    # Arrange
    snapshots = FakeSnapshots(None)
    sent = []
    target = _target(snapshots, [_merged_record()], sent)

    # Act
    target.execute()

    # Assert
    assert sent == [SyncBoardCommand()]


def test_should_send_no_sync_when_no_plan_merge_has_ever_landed():
    # Arrange
    snapshots = FakeSnapshots(None)
    sent = []
    target = _target(snapshots, [], sent)

    # Act
    target.execute()

    # Assert
    assert sent == []


def test_should_send_again_on_the_next_loop_when_the_sync_wrote_no_cache():
    # Arrange
    snapshots = FakeSnapshots(None)
    sent = []
    target = _target(snapshots, [_merged_record()], sent)

    # Act
    target.execute()
    target.execute()

    # Assert
    assert sent == [SyncBoardCommand(), SyncBoardCommand()]


def test_should_send_no_second_sync_when_the_cache_caught_up():
    # Arrange
    snapshots = FakeSnapshots(None)
    sent = []
    target = _target(snapshots, [_merged_record()], sent)

    # Act
    target.execute()
    snapshots.document = _cache()
    target.execute()

    # Assert
    assert sent == [SyncBoardCommand()]


def test_should_ignore_a_done_record_of_another_action():
    # Arrange
    snapshots = FakeSnapshots(None)
    sent = []
    target = _target(snapshots, [_merged_record(action="grade")], sent)

    # Act
    target.execute()

    # Assert
    assert sent == []


def test_should_read_a_cache_of_another_owner_as_absent():
    # Arrange
    snapshots = FakeSnapshots(_cache(owner="someone-else"))
    sent = []
    target = _target(snapshots, [_merged_record()], sent)

    # Act
    target.execute()

    # Assert
    assert sent == [SyncBoardCommand()]


def test_should_read_a_cache_of_another_project_as_absent():
    # Arrange
    snapshots = FakeSnapshots(_cache(project_number=PROJECT + 1))
    sent = []
    target = _target(snapshots, [_merged_record()], sent)

    # Act
    target.execute()

    # Assert
    assert sent == [SyncBoardCommand()]
