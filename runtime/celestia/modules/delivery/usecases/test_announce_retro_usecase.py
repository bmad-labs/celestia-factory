import logging
from pathlib import Path

from celestia.modules.delivery.commands.announce_retro_command import AnnounceRetroCommand
from celestia.modules.delivery.usecases.announce_retro_usecase import AnnounceRetroUseCase
from celestia.modules.delivery.usecases.fakes import NOW, FakeBus, FakeRecords
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.domain.constants.branches import REMOTE_STAGING_BRANCH
from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.rules.inbox import NOTICE, inbox_log
from celestia.shared.domain.rules.plan_retro import retro_request_id
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

DM = "delivery-manager"
EPICS = ".ai-aftifacts/planning-artifacts/epics.md"
EPIC_5 = WorkUnit("epic-5", "project", EPICS, "The unit before this one.")
QUICK = WorkUnit("spec-reset", "quick", ".ai-aftifacts/specs/spec-reset/SPEC.md", "One requirement.")
EPIC_6 = WorkUnit("epic-6", "project", EPICS, "The unit that ends.")
UNITS = [EPIC_5, QUICK, EPIC_6]
STORIES = [
    Story("5-1", "epic-5", "A Story", "feature", (), (), (), 1, None),
    Story("reset.1", "spec-reset", "A Story", "feature", (), (), (), 2, None),
    Story("6-1", "epic-6", "A Story", "feature", (), (), (), 3, None),
    Story("6-2", "epic-6", "The last Story", "feature", (), (), (), 4, None),
]
PROJECT_RETRO = ".ai-aftifacts/implementation-artifacts/epic-5-retro-{date}.md"


class StubPlan:
    """The plan port as the use case sees it: one read's units and Stories, or the read that refused."""

    def __init__(self, units=UNITS, stories=STORIES, error: Exception | None = None) -> None:
        self._units = list(units)
        self._stories = list(stories)
        self.error = error
        self.reads = 0

    def index(self):
        self.reads += 1
        if self.error is not None:
            raise self.error
        return list(self._units), list(self._stories)


class StubGit:
    """The git port as the use case sees it: one tree at one ref, and every read it was asked for."""

    def __init__(self, paths=()) -> None:
        self.paths = tuple(paths)
        self.reads: list[tuple] = []

    def ls_tree(self, path, ref):
        self.reads.append((path, ref))
        return self.paths


class GuardedRecords(FakeRecords):
    """The record store that refuses a second append, so only the key lookup can stop one."""

    def __init__(self) -> None:
        super().__init__()
        self.guard = False

    def append(self, path, record):
        if self.guard:
            raise AssertionError("a written item must be found, not appended again")
        return super().append(path, record)


def _gate(tmp_path: Path, *files: str) -> Path:
    """A merge worktree that holds the named files; the use case reads the ref, not this folder."""
    gate = tmp_path / "merge"
    for name in files:
        path = gate / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("# The retrospective\n", encoding="utf-8")
    return gate


def _target(
    tmp_path: Path, plan=None, records=None, bus=None, *paths: str
) -> tuple[AnnounceRetroUseCase, FakeRecords, FakeBus]:
    records = records or FakeRecords()
    bus = bus or FakeBus()
    target = AnnounceRetroUseCase(
        records, plan or StubPlan(), _gate(tmp_path), StubGit(paths), bus, now=lambda: NOW
    )
    return target, records, bus


def _items(records):
    return records.records(inbox_log(DM))


def test_should_write_one_dm_notice_when_the_units_last_story_is_merged(tmp_path):
    # Arrange
    target, records, bus = _target(tmp_path)

    # Act
    target.execute(AnnounceRetroCommand("6-2", "merged"))

    # Assert
    [item] = _items(records)
    assert (item.request_id, item.fields["to"], item.fields["item"]) == (
        retro_request_id(EPIC_6, "6-2", "merged"),
        DM,
        NOTICE,
    )
    assert bus.commands == [WakeAgentCommand(DM, NOTICE)]


def test_should_write_one_dm_notice_when_the_units_last_story_is_parked(tmp_path):
    # Arrange
    target, records, bus = _target(tmp_path)

    # Act
    target.execute(AnnounceRetroCommand("6-2", "parked"))

    # Assert
    [item] = _items(records)
    assert (item.request_id, "is parked" in item.fields["summary"]) == (
        retro_request_id(EPIC_6, "6-2", "parked"),
        True,
    )
    assert bus.commands == [WakeAgentCommand(DM, NOTICE)]


def test_should_write_nothing_when_a_mid_unit_story_is_merged(tmp_path):
    # Arrange
    target, records, bus = _target(tmp_path)

    # Act
    target.execute(AnnounceRetroCommand("6-1", "merged"))

    # Assert
    assert (records.appended, bus.commands) == ([], [])


def test_should_write_nothing_when_a_mid_unit_story_is_parked(tmp_path):
    # Arrange
    target, records, bus = _target(tmp_path)

    # Act
    target.execute(AnnounceRetroCommand("6-1", "parked"))

    # Assert
    assert (records.appended, bus.commands) == ([], [])


def test_should_write_one_notice_when_the_parked_unit_merges_after_the_park(tmp_path):
    # Arrange
    target, records, bus = _target(tmp_path)
    target.execute(AnnounceRetroCommand("6-2", "parked"))

    # Act
    target.execute(AnnounceRetroCommand("6-2", "merged"))

    # Assert
    items = _items(records)
    assert [item.request_id for item in items] == [
        retro_request_id(EPIC_6, "6-2", "parked"),
        retro_request_id(EPIC_6, "6-2", "merged"),
    ]
    assert len(bus.commands) == 2


def test_should_write_no_second_notice_when_the_unit_is_parked_twice(tmp_path):
    # Arrange
    target, records, bus = _target(tmp_path)
    target.execute(AnnounceRetroCommand("6-2", "parked"))

    # Act
    target.execute(AnnounceRetroCommand("6-2", "parked"))

    # Assert
    assert (len(_items(records)), len(bus.commands)) == (1, 1)


def test_should_write_no_second_notice_when_the_merge_is_replayed(tmp_path):
    # Arrange
    target, records, bus = _target(tmp_path)
    target.execute(AnnounceRetroCommand("6-2", "merged"))

    # Act
    target.execute(AnnounceRetroCommand("6-2", "merged"))

    # Assert
    assert (len(_items(records)), len(bus.commands)) == (1, 1)


def test_should_look_the_key_up_before_the_append_when_the_unit_already_has_a_retro_item(tmp_path):
    # Arrange
    records = GuardedRecords()
    target, _, _ = _target(tmp_path, records=records)
    target.execute(AnnounceRetroCommand("6-2", "merged"))
    records.guard = True

    # Act
    target.execute(AnnounceRetroCommand("6-2", "merged"))

    # Assert
    assert len(_items(records)) == 1


def test_should_wake_the_dm_once_when_the_notice_is_written(tmp_path):
    # Arrange
    target, _, bus = _target(tmp_path)

    # Act
    target.execute(AnnounceRetroCommand("6-2", "merged"))

    # Assert
    assert bus.commands == [WakeAgentCommand(DM, NOTICE)]


def test_should_name_the_concrete_previous_retro_file_when_one_exists(tmp_path):
    # Arrange
    records, bus = FakeRecords(), FakeBus()
    gate = _gate(tmp_path, ".ai-aftifacts/implementation-artifacts/epic-5-retro-2030-01-01.md")
    git = StubGit(
        (
            PROJECT_RETRO.format(date="2026-11-03"),
            PROJECT_RETRO.format(date="2026-11-06"),
        )
    )
    plan = StubPlan(units=[EPIC_5, EPIC_6], stories=[STORIES[0], STORIES[3]])
    target = AnnounceRetroUseCase(records, plan, gate, git, bus, now=lambda: NOW)

    # Act
    target.execute(AnnounceRetroCommand("6-2", "merged"))

    # Assert
    [item] = _items(records)
    assert item.fields["summary"] == (
        "The last Story of epic-6 is merged; run `bmad-retrospective -H 6` and pass the previous "
        "retrospective."
    )
    assert item.fields["ref"] == PROJECT_RETRO.format(date="2026-11-06")
    assert git.reads == [(gate, REMOTE_STAGING_BRANCH)]


def test_should_name_the_spec_folder_and_no_previous_retrospective_when_the_unit_is_the_first(tmp_path):
    # Arrange
    target, records, _ = _target(
        tmp_path,
        plan=StubPlan(units=[QUICK], stories=[STORIES[1]]),
    )

    # Act
    target.execute(AnnounceRetroCommand("reset.1", "merged"))

    # Assert
    [item] = _items(records)
    assert item.fields["summary"] == (
        "The last Story of spec-reset is merged; run `bmad-retrospective "
        "-H .ai-aftifacts/specs/spec-reset`, with no previous retrospective."
    )
    assert item.fields["ref"] == QUICK.path


def test_should_write_a_notice_for_the_new_last_story_when_a_replan_moves_the_unit_end(tmp_path):
    # Arrange
    records, bus = FakeRecords(), FakeBus()
    first = _target(
        tmp_path,
        StubPlan(units=[EPIC_6], stories=STORIES[2:]),
        records,
        bus,
    )
    first[0].execute(AnnounceRetroCommand("6-2", "merged"))
    new_story = Story("6-3", "epic-6", "The new last Story", "feature", (), (), (), 5, None)
    replanned = _target(
        tmp_path,
        StubPlan(units=[EPIC_6], stories=(*STORIES[2:], new_story)),
        records,
        bus,
    )

    # Act
    replanned[0].execute(AnnounceRetroCommand("6-3", "merged"))

    # Assert
    items = _items(records)
    assert [item.request_id for item in items] == [
        retro_request_id(EPIC_6, "6-2", "merged"),
        retro_request_id(EPIC_6, "6-3", "merged"),
    ]
    assert len(bus.commands) == 2


def test_should_say_no_previous_retro_exists_when_the_previous_unit_has_none(tmp_path):
    # Arrange
    target, records, _ = _target(tmp_path)

    # Act
    target.execute(AnnounceRetroCommand("6-2", "merged"))

    # Assert
    [item] = _items(records)
    assert item.fields["summary"] == (
        "The last Story of epic-6 is merged; run `bmad-retrospective -H 6`, and the previous unit, "
        "spec-reset, has no retrospective."
    )
    assert item.fields["ref"] == QUICK.path


def test_should_log_and_write_nothing_when_the_plan_cannot_be_read(tmp_path, caplog):
    # Arrange
    target, records, bus = _target(
        tmp_path, plan=StubPlan(error=FactoryError(ErrorCode.PLAN_INVALID, "bad plan"))
    )

    # Act
    with caplog.at_level(logging.WARNING):
        target.execute(AnnounceRetroCommand("6-2", "merged"))

    # Assert
    assert (records.appended, bus.commands) == ([], [])
    assert "bad plan" in caplog.text


def test_should_log_a_warning_when_the_plan_names_no_such_story(tmp_path, caplog):
    # Arrange
    target, records, bus = _target(tmp_path)

    # Act
    with caplog.at_level(logging.WARNING):
        target.execute(AnnounceRetroCommand("6-9", "merged"))

    # Assert
    assert (records.appended, bus.commands) == ([], [])
    assert "6-9" in caplog.text


def test_should_log_and_leave_the_merge_done_when_the_retro_notice_cannot_be_written(tmp_path, caplog):
    # Arrange
    target, records, bus = _target(tmp_path)
    records.failures[inbox_log(DM)] = [OSError("the disk is full")]

    # Act
    with caplog.at_level(logging.WARNING):
        target.execute(AnnounceRetroCommand("6-2", "merged"))

    # Assert
    assert (records.appended, bus.commands) == ([], [])
    assert "the disk is full" in caplog.text
