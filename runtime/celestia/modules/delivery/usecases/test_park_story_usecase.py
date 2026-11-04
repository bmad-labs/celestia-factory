from datetime import UTC, datetime

import pytest

from celestia.modules.control.usecases.fakes import FakeBus, FakeRegistry, FakeSnapshots
from celestia.modules.delivery.commands.park_story_command import ParkStoryCommand
from celestia.modules.delivery.usecases.park_story_usecase import ParkStoryUseCase
from celestia.modules.sessions.commands.stop_session_command import StopSessionCommand
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 4, 8, 0, tzinfo=UTC)
LAB = "lab-1"
STORY = "4-9"
OTHER = "4-8"
ENTRY = {
    "path": "/home/work/lab-1/story-4-9",
    "kind": "story",
    "owner": "lab-1-dev",
    "lab_id": LAB,
    "story_id": STORY,
    "branch": "story/4-9-park-a-waiting-story",
    "head": "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345",
    "dirty": True,
}


def _document(*entries):
    return {"updated_at": "2026-11-04T07:00:00Z", "worktrees": list(entries)}


def _dev(story_id):
    return make_session("lab-1-dev", Role.DEV, f"session-{story_id}", 42, story_id=story_id)


def _target(documents=None, sessions=None, failures=None):
    snapshots = FakeSnapshots(documents)
    registry = FakeRegistry([_dev(STORY)] if sessions is None else sessions)
    bus = FakeBus()
    bus.failures = list(failures or [])
    return ParkStoryUseCase(snapshots, registry, bus, lambda: NOW), snapshots, bus


def test_should_mark_the_storys_entry_and_end_its_dev_session_when_a_story_parks():
    # Arrange
    target, snapshots, bus = _target({"worktrees.json": _document(ENTRY)})

    # Act
    target.execute(ParkStoryCommand(STORY, LAB))

    # Assert
    assert snapshots.read("worktrees.json") == {
        "updated_at": "2026-11-04T08:00:00Z",
        "worktrees": [{**ENTRY, "parked": True}],
    }
    assert bus.commands == [StopSessionCommand("lab-1-dev", "story-end")]


def test_should_keep_every_field_the_entry_held_when_the_park_mark_lands():
    # Arrange
    target, snapshots, _ = _target({"worktrees.json": _document(ENTRY)})

    # Act
    target.execute(ParkStoryCommand(STORY, LAB))

    # Assert
    [entry] = snapshots.read("worktrees.json")["worktrees"]
    assert {name: entry[name] for name in ENTRY} == ENTRY


def test_should_stamp_the_park_with_the_current_time_when_the_entry_is_marked():
    # Arrange
    target, snapshots, _ = _target({"worktrees.json": _document(ENTRY)})

    # Act
    target.execute(ParkStoryCommand(STORY, LAB))

    # Assert
    assert snapshots.read("worktrees.json")["updated_at"] == "2026-11-04T08:00:00Z"


def test_should_mark_no_entry_and_still_end_the_session_when_the_story_has_no_worktree_entry():
    # Arrange
    target, snapshots, bus = _target({"worktrees.json": _document()})

    # Act
    target.execute(ParkStoryCommand(STORY, LAB))

    # Assert
    assert snapshots.read("worktrees.json") == _document()
    assert bus.commands == [StopSessionCommand("lab-1-dev", "story-end")]


def test_should_write_nothing_and_still_end_the_session_when_no_worktrees_file_exists():
    # Arrange
    target, snapshots, bus = _target()

    # Act
    target.execute(ParkStoryCommand(STORY, LAB))

    # Assert
    assert snapshots.documents == {}
    assert bus.commands == [StopSessionCommand("lab-1-dev", "story-end")]


def test_should_leave_another_storys_entry_alone_when_this_story_parks():
    # Arrange
    other = {**ENTRY, "path": "/home/work/lab-1/story-4-8", "story_id": OTHER, "branch": "story/4-8-x"}
    target, snapshots, _ = _target({"worktrees.json": _document(ENTRY, other)})

    # Act
    target.execute(ParkStoryCommand(STORY, LAB))

    # Assert
    assert snapshots.read("worktrees.json")["worktrees"] == [{**ENTRY, "parked": True}, other]


def test_should_write_nothing_again_when_the_entry_already_reads_parked():
    # Arrange
    parked = {**ENTRY, "parked": True}
    target, snapshots, bus = _target({"worktrees.json": _document(parked)})

    # Act
    target.execute(ParkStoryCommand(STORY, LAB))

    # Assert
    assert snapshots.read("worktrees.json") == _document(parked)
    assert bus.commands == [StopSessionCommand("lab-1-dev", "story-end")]


def test_should_end_no_session_when_the_labs_dev_builds_another_story():
    # Arrange
    target, snapshots, bus = _target({"worktrees.json": _document(ENTRY)}, sessions=[_dev(OTHER)])

    # Act
    target.execute(ParkStoryCommand(STORY, LAB))

    # Assert
    assert bus.commands == []
    assert snapshots.read("worktrees.json")["worktrees"] == [{**ENTRY, "parked": True}]


def test_should_end_no_session_when_the_story_has_no_live_dev_session():
    # Arrange
    target, snapshots, bus = _target({"worktrees.json": _document(ENTRY)}, sessions=[])

    # Act
    target.execute(ParkStoryCommand(STORY, LAB))

    # Assert
    assert bus.commands == []
    assert snapshots.read("worktrees.json")["worktrees"] == [{**ENTRY, "parked": True}]


def test_should_leave_the_entry_unmarked_when_the_stop_is_refused():
    # Arrange
    target, snapshots, _ = _target(
        {"worktrees.json": _document(ENTRY)},
        failures=[FactoryError(ErrorCode.CONFIG_INVALID, "no tmux server")],
    )
    act = lambda: target.execute(ParkStoryCommand(STORY, LAB))

    # Act
    with pytest.raises(FactoryError):
        act()

    # Assert
    assert snapshots.read("worktrees.json") == _document(ENTRY)
