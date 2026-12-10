from pathlib import Path

from celestia.modules.delivery.usecases.announce_release_usecase import AnnounceReleaseUseCase
from celestia.modules.delivery.usecases.fakes import NOW, FakeBus, FakeRecords
from celestia.modules.publishing.usecases.fakes import FakeGit
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.rules.inbox import NOTICE, inbox_log
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

DM = "delivery-manager"
PATH = ".ai-aftifacts/planning-artifacts/epics.md"
TREE = Path("/h/gate/readiness")
SHA = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
EPIC = WorkUnit("epic-6", "project", PATH, "One Feature.")
OTHER = WorkUnit("epic-7", "project", PATH, "The next Feature.")


class StubPlan:
    """The plan port as the loop sees it: one read's units and Stories, or the read that refused."""

    def __init__(self, units, stories, error: Exception | None = None) -> None:
        self._units = list(units)
        self._stories = list(stories)
        self.error = error
        self.reads = 0

    def index(self):
        self.reads += 1
        if self.error is not None:
            raise self.error
        return list(self._units), list(self._stories)

    def replace(self, stories) -> None:
        """The next read sees the plan the PO wrote since."""
        self._stories = list(stories)


class CountingRecords(FakeRecords):
    """The record store, counting every `append` call so a repeat write attempt is visible."""

    def __init__(self) -> None:
        super().__init__()
        self.appends = 0

    def append(self, path, record):
        self.appends += 1
        return super().append(path, record)


def _story(story_id: str, unit: str, order: int, status: str | None, kind: str = "feature") -> Story:
    return Story(
        id=story_id,
        unit=unit,
        title=f"Story {story_id}",
        kind=kind,
        depends_on=(),
        touches=(),
        blueprint_refs=(),
        order=order,
        spec_file=None,
        status=status,
    )


def _git(*, repository: bool = True, head: str | None = SHA) -> FakeGit:
    return FakeGit(
        repositories={TREE} if repository else set(),
        refs={} if head is None else {"HEAD": head},
    )


def _target(
    plan: StubPlan, git: FakeGit | None = None
) -> tuple[AnnounceReleaseUseCase, FakeRecords, FakeBus]:
    records = FakeRecords()
    bus = FakeBus()
    target = AnnounceReleaseUseCase(records, plan, git or _git(), TREE, bus, now=lambda: NOW)
    return target, records, bus


def test_should_append_one_notice_and_wake_the_dm_when_a_unit_is_done():
    # Arrange
    target, records, bus = _target(StubPlan([EPIC], [_story("6-1", "epic-6", 1, "done")]))

    # Act
    target.execute_loop()

    # Assert
    [item] = records.paths[inbox_log(DM)]
    assert (item.kind, item.agent, item.request_id) == (
        "inbox.item",
        "runner",
        "runner:release:epic-6:1",
    )
    assert item.fields["item"] == NOTICE
    assert item.fields["to"] == DM
    assert item.fields["ref"] == PATH
    assert "epic-6" in item.fields["summary"]
    assert SHA[:7] in item.fields["summary"]
    assert item.time == "2026-11-02T09:00:00.000Z"
    assert bus.commands == [WakeAgentCommand(DM, NOTICE)]


def test_should_name_the_open_setup_story_and_its_pr_in_the_notice():
    # Arrange
    plan = StubPlan(
        [EPIC],
        [
            _story("6-1", "epic-6", 1, "done"),
            _story("6-2", "epic-6", 2, "in-review", kind="setup"),
        ],
    )
    target, records, _bus = _target(plan)
    records.append(
        "runs/6-2/state.jsonl",
        Record.create(
            "delivery-manager",
            "run.state-changed",
            "seed:6-2",
            {"story_id": "6-2", "from": None, "to": "parked", "lab_id": "lab-1", "pr": 80},
            NOW,
        ),
    )

    # Act
    target.execute_loop()

    # Assert
    [item] = records.paths[inbox_log(DM)]
    assert "Every feature and fix Story of epic-6" in item.fields["summary"]
    assert "setup Story `6-2` (PR #80)" in item.fields["summary"]


def test_should_represent_every_open_setup_story_when_three_are_open():
    # Arrange
    first_id = "todo-cli.setup-add-github-pull-request-template-md"
    second_id = "todo-cli.setup-add-a-contributing-guide-and-code-of-conduct"
    plan = StubPlan(
        [EPIC],
        [
            _story("6-1", "epic-6", 1, "done"),
            _story(first_id, "epic-6", 2, "in-review", kind="setup"),
            _story(second_id, "epic-6", 3, "in-review", kind="setup"),
            _story("todo-cli.setup-pr-template", "epic-6", 4, "draft", kind="setup"),
        ],
    )
    target, records, _bus = _target(plan)
    for story_id, pr in ((first_id, 80), (second_id, 82)):
        records.append(
            f"runs/{story_id}/state.jsonl",
            Record.create(
                "delivery-manager",
                "run.state-changed",
                f"seed:{story_id}",
                {"story_id": story_id, "from": None, "to": "parked", "lab_id": "lab-1", "pr": pr},
                NOW,
            ),
        )

    # Act
    target.execute_loop()

    # Assert
    [item] = records.paths[inbox_log(DM)]
    notice_text = item.fields["summary"]
    assert "3 setup Stories" in notice_text
    assert "and 1 more" in notice_text
    assert first_id in notice_text


def test_should_write_no_second_notice_when_the_setup_story_merges_later():
    # Arrange
    plan = StubPlan(
        [EPIC],
        [
            _story("6-1", "epic-6", 1, "done"),
            _story("6-2", "epic-6", 2, "in-review", kind="setup"),
        ],
    )
    target, records, _bus = _target(plan)
    target.execute_loop()

    # Act
    plan.replace(
        [
            _story("6-1", "epic-6", 1, "done"),
            _story("6-2", "epic-6", 2, "done", kind="setup"),
        ]
    )
    target.execute_loop()

    # Assert
    assert len(records.paths[inbox_log(DM)]) == 1


def test_should_read_the_plan_once_when_two_units_are_ready():
    # Arrange
    plan = StubPlan([EPIC, OTHER], [_story("7-1", "epic-7", 1, "done"), _story("6-1", "epic-6", 2, "done")])
    target, records, _bus = _target(plan)

    # Act
    target.execute_loop()

    # Assert
    assert plan.reads == 1
    assert len(records.paths[inbox_log(DM)]) == 2


def test_should_write_nothing_when_a_story_is_not_done():
    # Arrange
    stories = [_story("6-1", "epic-6", 1, "done"), _story("6-2", "epic-6", 2, "in-review")]
    target, records, bus = _target(StubPlan([EPIC], stories))

    # Act
    target.execute_loop()

    # Assert
    assert records.appended == []
    assert bus.commands == []


def test_should_write_one_item_per_unit_in_plan_order_when_both_are_done():
    # Arrange
    stories = [_story("7-1", "epic-7", 1, "done"), _story("6-1", "epic-6", 2, "done")]
    target, records, bus = _target(StubPlan([EPIC, OTHER], stories))

    # Act
    target.execute_loop()

    # Assert
    assert [record.request_id for record in records.paths[inbox_log(DM)]] == [
        "runner:release:epic-7:1",
        "runner:release:epic-6:1",
    ]
    assert bus.commands == [WakeAgentCommand(DM, NOTICE), WakeAgentCommand(DM, NOTICE)]


def test_should_announce_only_the_unit_that_has_a_done_story_when_another_has_none():
    # Arrange
    target, records, bus = _target(StubPlan([EPIC, OTHER], [_story("6-1", "epic-6", 1, "done")]))

    # Act
    target.execute_loop()

    # Assert
    [item] = records.paths[inbox_log(DM)]
    assert item.request_id == "runner:release:epic-6:1"
    assert "epic-7" not in [record.request_id for record in records.paths[inbox_log(DM)]]
    assert bus.commands == [WakeAgentCommand(DM, NOTICE)]


def test_should_write_no_second_item_and_no_second_wake_when_the_loop_runs_twice():
    # Arrange
    records = CountingRecords()
    bus = FakeBus()
    target = AnnounceReleaseUseCase(
        records,
        StubPlan([EPIC], [_story("6-1", "epic-6", 1, "done")]),
        _git(),
        TREE,
        bus,
        now=lambda: NOW,
    )

    # Act
    target.execute_loop()
    target.execute_loop()

    # Assert
    assert records.appends == 1
    assert len(records.paths[inbox_log(DM)]) == 1
    assert bus.commands == [WakeAgentCommand(DM, NOTICE)]


def test_should_announce_again_when_the_unit_gained_a_story_that_is_now_done():
    # Arrange
    plan = StubPlan([EPIC], [_story("6-1", "epic-6", 1, "done")])
    target, records, bus = _target(plan)
    target.execute_loop()
    plan.replace([_story("6-1", "epic-6", 1, "done"), _story("6-2", "epic-6", 2, "in-review")])
    target.execute_loop()

    # Act
    plan.replace([_story("6-1", "epic-6", 1, "done"), _story("6-2", "epic-6", 2, "done")])
    target.execute_loop()

    # Assert
    assert [record.request_id for record in records.paths[inbox_log(DM)]] == [
        "runner:release:epic-6:1",
        "runner:release:epic-6:2",
    ]
    assert bus.commands == [WakeAgentCommand(DM, NOTICE), WakeAgentCommand(DM, NOTICE)]


def test_should_write_nothing_when_the_tree_is_not_a_repository(caplog):
    # Arrange
    target, records, bus = _target(
        StubPlan([EPIC], [_story("6-1", "epic-6", 1, "done")]), _git(repository=False)
    )

    # Act
    with caplog.at_level("WARNING"):
        target.execute_loop()

    # Assert
    assert records.appended == []
    assert bus.commands == []
    assert "is not a repository" in caplog.text


def test_should_write_nothing_when_the_tree_has_no_head(caplog):
    # Arrange
    target, records, bus = _target(StubPlan([EPIC], [_story("6-1", "epic-6", 1, "done")]), _git(head=None))

    # Act
    with caplog.at_level("WARNING"):
        target.execute_loop()

    # Assert
    assert records.appended == []
    assert bus.commands == []
    assert "has no HEAD" in caplog.text


def test_should_log_and_write_nothing_when_the_plan_names_no_story(caplog):
    # Arrange
    target, records, bus = _target(StubPlan([], []))

    # Act
    with caplog.at_level("INFO"):
        target.execute_loop()

    # Assert
    assert records.appended == []
    assert bus.commands == []
    assert "names no Story" in caplog.text


def test_should_warn_and_write_nothing_when_the_plan_cannot_be_read(caplog):
    # Arrange
    error = FactoryError(ErrorCode.PLAN_INVALID, "CF408: work unit epic-6 is listed twice")
    target, records, bus = _target(StubPlan([], [], error))

    # Act
    with caplog.at_level("WARNING"):
        target.execute_loop()

    # Assert
    assert records.appended == []
    assert bus.commands == []
    assert "CF408" in caplog.text and "nothing announced" in caplog.text


def test_should_keep_the_item_when_the_wake_fails(caplog):
    # Arrange
    target, records, bus = _target(StubPlan([EPIC], [_story("6-1", "epic-6", 1, "done")]))
    bus.failures = [FactoryError(ErrorCode.SESSION_NOT_FACTORY, "CF207: no session")]

    # Act
    with caplog.at_level("WARNING"):
        target.execute_loop()

    # Assert
    assert len(records.paths[inbox_log(DM)]) == 1
    assert "release wake failed" in caplog.text


def test_should_warn_and_wake_nobody_when_the_notice_cannot_be_written(caplog):
    # Arrange
    target, records, bus = _target(StubPlan([EPIC], [_story("6-1", "epic-6", 1, "done")]))
    records.failures[inbox_log(DM)] = [FactoryError(ErrorCode.LOCK_TIMEOUT, "CF301: no lock")]

    # Act
    with caplog.at_level("WARNING"):
        target.execute_loop()

    # Assert
    assert records.paths.get(inbox_log(DM)) is None
    assert bus.commands == []
    assert "was lost" in caplog.text


def test_should_name_the_next_loop_the_same_request_id_when_the_notice_was_lost():
    # Arrange
    target, records, _bus = _target(StubPlan([EPIC], [_story("6-1", "epic-6", 1, "done")]))
    records.failures[inbox_log(DM)] = [FactoryError(ErrorCode.LOCK_TIMEOUT, "CF301: no lock")]
    target.execute_loop()

    # Act
    target.execute_loop()

    # Assert
    [item] = records.paths[inbox_log(DM)]
    assert item.request_id == "runner:release:epic-6:1"
    assert item.time == "2026-11-02T09:00:00.000Z"
