import os
from dataclasses import dataclass
from datetime import UTC, datetime

import pytest

from celestia.modules.control.usecases.fakes import FakeBus, FakeLocks
from celestia.modules.delivery.commands.dispatch_story_command import DispatchStoryCommand
from celestia.modules.delivery.models.dispatch_held import DispatchHeld
from celestia.modules.delivery.usecases.dispatch_story_usecase import TRASH, DispatchStoryUseCase
from celestia.modules.delivery.usecases.refresh_worktrees_usecase import RefreshWorktreesUseCase
from celestia.modules.publishing.usecases.fakes import FakeAppToken, FakeGit
from celestia.modules.sessions.usecases.fakes import FakeProcess, FakeRegistry
from celestia.shared.api.impl.git_cli_api import GitCliApi
from celestia.shared.api.impl.git_test_repos import make_origin, push_change, run_git
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.story import Story
from celestia.shared.domain.entities.work_unit import WorkUnit
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.json_snapshot_repository import JsonSnapshotRepository
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 3, 8, 0, tzinfo=UTC)
SHA = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
OTHER_SHA = "0a1b2c3d4e5f60718293a4b5c6d7e8f901234567"
LAB = "lab-1"
STORY = "4-3"
TITLE = "Dispatch a fresh Dev Agent per Story"
BRANCH = "story/4-3-dispatch-a-fresh-dev-agent-per-story"
UNIT = "epic-4"
EPICS = ".ai-aftifacts/planning-artifacts/epics.md"
IMPLEMENTATION = ".ai-aftifacts/implementation-artifacts"
CONTEXT = f"{IMPLEMENTATION}/epic-4-context.md"
OTHER_CONTEXT = f"{IMPLEMENTATION}/epic-5-context.md"
SPEC = f"{IMPLEMENTATION}/spec-4-3-dispatch-a-fresh-agent.md"
QUICK_UNIT_SPEC = ".ai-aftifacts/specs/spec-add-login/SPEC.md"
QUICK_STORY_SPEC = ".ai-aftifacts/specs/spec-add-login/stories/1-set-the-toolchain.md"


class FakePlan:
    """The plan as the dispatch reads it: units, Stories and their spec paths."""

    def __init__(self, stories, units=None):
        self._units = list(units or [WorkUnit(UNIT, "project", EPICS, "Several Stories share a design.")])
        self._stories = list(stories)

    def work_units(self):
        return list(self._units)

    def stories(self):
        return list(self._stories)

    def story(self, story_id):
        found = next((story for story in self._stories if story.id == story_id), None)
        if found is None:
            raise FactoryError(ErrorCode.UNKNOWN_STORY, f"{story_id} is not a Story in the plan")
        return found


def _story(story_id=STORY, unit=UNIT, title=TITLE, status=None, kind="feature"):
    return Story(
        id=story_id,
        unit=unit,
        title=title,
        kind=kind,
        depends_on=(),
        touches=("src/**",),
        blueprint_refs=(),
        order=1,
        spec_file=None,
        status=status,
    )


class CheckingOutGit(FakeGit):
    """`FakeGit` that lays a checkout out, and leaves its files old, as `worktree add` does."""

    def __init__(self, files=(), **options):
        super().__init__(**options)
        self.checkout_files = list(files)

    def worktree_add(self, path, worktree, branch, start):
        super().worktree_add(path, worktree, branch, start)
        for name in self.checkout_files:
            file = worktree / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text("x\n", encoding="utf-8")
            os.utime(file, (0, 0))


@dataclass
class World:
    home: FactoryHome
    records: JsonlRecordRepository
    snapshots: JsonSnapshotRepository
    git: FakeGit
    bus: FakeBus
    registry: FakeRegistry
    target: DispatchStoryUseCase

    @property
    def worktree(self):
        return self.home.work / LAB / f"story-{STORY}"


def _world(
    tmp_path,
    *,
    stories=None,
    git=None,
    flow="project",
    unit_path=EPICS,
    claim=SHA,
    sessions=(),
    locks=None,
    process=None,
    snapshots=None,
    main_branch=None,
):
    home = FactoryHome(tmp_path / "home")
    home.work.mkdir(parents=True)
    journal = FileWriteJournal(tmp_path / "journal.txt")
    records = JsonlRecordRepository(tmp_path / "factory", journal, JsonschemaValidator(), lambda: NOW)
    snapshots = snapshots or JsonSnapshotRepository(tmp_path / "factory", journal)
    planned = [_story()] if stories is None else stories
    if claim is not None:
        records.append(
            f"runs/{planned[0].id}/state.jsonl",
            Record.create(
                "delivery-manager",
                "run.state-changed",
                f"seed:{planned[0].id}",
                {"story_id": planned[0].id, "from": None, "to": "claimed", "lab_id": LAB, "sha": claim},
                NOW,
            ),
        )
    records.append(
        "labs.jsonl",
        Record.create(
            "runner",
            "lab.created",
            f"runner:lab-create:{LAB}",
            {
                "lab_id": LAB,
                "work_unit": UNIT,
                "term_set": "enterprise",
                "lab_name": "Haravatat",
                "dev_name": "Kaveh",
                "validator_name": "Ganyu",
                "port_base": 4100,
            },
            NOW,
        ),
    )
    units = [WorkUnit(planned[0].unit, flow, unit_path, "Several Stories share a design.")]
    git = git or CheckingOutGit(files=(CONTEXT,), refs={"HEAD": SHA})
    bus = FakeBus()
    registry = FakeRegistry(sessions)
    locks = locks or FakeLocks()
    process = process or FakeProcess()
    target = DispatchStoryUseCase(
        FakePlan(planned, units),
        git,
        FakeAppToken(),
        records,
        snapshots,
        registry,
        locks,
        process,
        bus,
        home,
        lambda: NOW,
        main_branch=main_branch or MainBranch(),
    )
    return World(home, records, snapshots, git, bus, registry, target)


def _claim():
    return DispatchStoryCommand(STORY, LAB)


def _worktrees(world):
    return world.snapshots.read("worktrees.json")


def test_should_add_the_story_worktree_from_the_claim_sha_when_a_story_is_claimed(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    presented = world.target.execute(_claim())

    # Assert
    assert presented.to_data() == {
        "story_id": STORY,
        "dispatched": True,
        "path": str(world.worktree),
        "branch": BRANCH,
    }
    assert ("worktree_add", world.home.work, world.worktree, BRANCH, SHA) in world.git.calls


def test_should_create_a_setup_worktree_from_main_and_record_kind_setup_when_the_story_kind_is_setup(
    tmp_path,
):
    # Arrange
    main = "a" * 40
    claimed = "b" * 40
    git = CheckingOutGit(
        files=(CONTEXT,),
        refs={"HEAD": claimed, "refs/remotes/origin/main": main},
    )
    world = _world(tmp_path, stories=[_story(kind="setup")], claim=claimed, git=git)
    branch = f"setup/{TITLE.casefold().replace(' ', '-')}"

    # Act
    presented = world.target.execute(_claim())

    # Assert
    assert presented.to_data() == {
        "story_id": STORY,
        "dispatched": True,
        "path": str(world.worktree),
        "branch": branch,
    }
    assert ("worktree_add", world.home.work, world.worktree, branch, main) in world.git.calls
    [entry] = _worktrees(world)["worktrees"]
    assert (entry["kind"], entry["branch"]) == ("setup", branch)


def test_should_create_a_setup_worktree_from_the_configured_branch_when_main_branch_is_set(tmp_path):
    # Arrange
    idea = "a" * 40
    claimed = "b" * 40
    git = CheckingOutGit(
        files=(CONTEXT,),
        refs={"HEAD": claimed, "refs/remotes/origin/main": "c" * 40, "refs/remotes/origin/idea/x": idea},
    )
    world = _world(
        tmp_path, stories=[_story(kind="setup")], claim=claimed, git=git, main_branch=MainBranch("idea/x")
    )
    branch = f"setup/{TITLE.casefold().replace(' ', '-')}"

    # Act
    world.target.execute(_claim())

    # Assert
    assert ("worktree_add", world.home.work, world.worktree, branch, idea) in world.git.calls


def test_should_copy_the_plan_spec_untracked_when_a_setup_story_is_dispatched(tmp_path):
    # Arrange: the plan tree holds the Story spec; the setup branch starts from `main`, which does not.
    origin = make_origin(tmp_path)
    main = run_git("rev-parse", "main", cwd=origin).strip()
    text = "---\nstatus: 'ready-for-dev'\n---\n\n# Set the toolchain\n"
    push_change(origin, "staging", SPEC, text, tmp_path / "staging-change", start="main")
    world = _world(tmp_path, stories=[_story(kind="setup")], git=GitCliApi(), claim=main)
    world.git.clone(str(origin), world.home.work, "token")

    # Act
    world.target.execute(_claim())

    # Assert
    assert (world.worktree / SPEC).read_text() == text
    assert SPEC in run_git("ls-files", "--others", "--exclude-standard", cwd=world.worktree).splitlines()
    assert SPEC not in run_git("ls-tree", "-r", "--name-only", "HEAD", cwd=world.worktree).splitlines()


def test_should_copy_the_unit_spec_untracked_when_a_setup_story_dispatches(tmp_path):
    # Arrange: `staging` holds the Story spec and the quick unit's `SPEC.md`; `main` holds neither.
    origin = make_origin(tmp_path)
    main = run_git("rev-parse", "main", cwd=origin).strip()
    story_spec = "---\nstatus: 'ready-for-dev'\n---\n\n# Set the toolchain\n"
    unit_spec = "# Login spec\n\nThe unit design.\n"
    push_change(origin, "staging", QUICK_STORY_SPEC, story_spec, tmp_path / "story-spec", start="main")
    push_change(origin, "staging", QUICK_UNIT_SPEC, unit_spec, tmp_path / "unit-spec", start="main")
    story = _story(story_id="add-login.1", unit="spec-add-login", kind="setup")
    world = _world(
        tmp_path,
        stories=[story],
        flow="quick",
        unit_path=QUICK_UNIT_SPEC,
        git=GitCliApi(),
        claim=main,
    )
    world.git.clone(str(origin), world.home.work, "token")
    worktree = world.home.work / LAB / "story-add-login.1"

    # Act
    world.target.execute(DispatchStoryCommand("add-login.1", LAB))

    # Assert
    assert (worktree / QUICK_UNIT_SPEC).read_text() == unit_spec
    others = run_git("ls-files", "--others", "--exclude-standard", cwd=worktree).splitlines()
    assert QUICK_UNIT_SPEC in others
    assert QUICK_UNIT_SPEC not in run_git("ls-tree", "-r", "--name-only", "HEAD", cwd=worktree).splitlines()


def test_should_copy_the_unit_spec_when_the_story_spec_is_missing(tmp_path):
    # Arrange: `staging` holds the unit's `SPEC.md`, but no Story spec for it.
    origin = make_origin(tmp_path)
    main = run_git("rev-parse", "main", cwd=origin).strip()
    unit_spec = "# Login spec\n\nThe unit design.\n"
    push_change(origin, "staging", QUICK_UNIT_SPEC, unit_spec, tmp_path / "unit-spec", start="main")
    story = _story(story_id="add-login.1", unit="spec-add-login", kind="setup")
    world = _world(
        tmp_path,
        stories=[story],
        flow="quick",
        unit_path=QUICK_UNIT_SPEC,
        git=GitCliApi(),
        claim=main,
    )
    world.git.clone(str(origin), world.home.work, "token")
    worktree = world.home.work / LAB / "story-add-login.1"

    # Act
    world.target.execute(DispatchStoryCommand("add-login.1", LAB))

    # Assert
    assert (worktree / QUICK_UNIT_SPEC).read_text() == unit_spec


def test_should_keep_an_existing_unit_spec_when_the_dispatch_reruns(tmp_path):
    # Arrange: the Dev already edited the unit spec in a reused setup worktree.
    branch = f"setup/{TITLE.casefold().replace(' ', '-')}"
    git = CheckingOutGit(files=(CONTEXT,), refs={"HEAD": SHA, "refs/remotes/origin/main": SHA})
    world = _world(tmp_path, stories=[_story(kind="setup")], unit_path=EPICS, git=git)
    world.worktree.mkdir(parents=True)
    (world.worktree / ".git").write_text("gitdir: elsewhere\n")
    git.branches[world.worktree] = branch
    world.snapshots.replace(
        "worktrees.json",
        {"worktrees": [{"path": str(world.worktree), "kind": "setup", "story_id": STORY, "branch": branch}]},
    )
    edited = "# The Epic, as the Dev edited it\n"
    unit_file = world.worktree / EPICS
    unit_file.parent.mkdir(parents=True)
    unit_file.write_text(edited, encoding="utf-8")
    git.files = {
        f"origin/staging:{SPEC}": "---\nstatus: 'ready-for-dev'\n---\n",
        f"origin/staging:{EPICS}": "# The Epic from staging\n",
    }

    # Act
    world.target.execute(_claim())

    # Assert
    assert unit_file.read_text() == edited


def test_should_not_copy_the_plan_spec_when_the_story_is_a_feature(tmp_path):
    # Arrange: the same plan tree; a feature Story is dispatched unchanged.
    origin = make_origin(tmp_path)
    main = run_git("rev-parse", "main", cwd=origin).strip()
    push_change(
        origin,
        "staging",
        SPEC,
        "---\nstatus: 'ready-for-dev'\n---\n",
        tmp_path / "staging-change",
        start="main",
    )
    world = _world(tmp_path, git=GitCliApi(), claim=main)
    world.git.clone(str(origin), world.home.work, "token")

    # Act
    world.target.execute(_claim())

    # Assert
    assert not (world.worktree / SPEC).exists()


def test_should_reuse_the_setup_worktree_when_a_second_dispatch_finds_its_branch(tmp_path):
    # Arrange
    branch = f"setup/{TITLE.casefold().replace(' ', '-')}"
    git = CheckingOutGit(
        files=(CONTEXT,),
        refs={"HEAD": SHA, "refs/remotes/origin/main": SHA},
        branches={},
    )
    world = _world(tmp_path, stories=[_story(kind="setup")], git=git)
    git.branches[world.worktree] = branch
    world.snapshots.replace(
        "worktrees.json",
        {"worktrees": [{"path": str(world.worktree), "kind": "setup", "story_id": STORY, "branch": branch}]},
    )

    # Act
    presented = world.target.execute(_claim())

    # Assert
    assert presented.to_data()["branch"] == branch
    assert not any(call[0] == "worktree_add" for call in git.calls)


def test_should_add_the_story_worktree_with_no_start_when_the_branch_survives(tmp_path):
    # Arrange
    git = CheckingOutGit(files=(CONTEXT,), refs={"HEAD": SHA, f"refs/heads/{BRANCH}": OTHER_SHA})
    world = _world(tmp_path, git=git)

    # Act
    world.target.execute(_claim())

    # Assert
    assert ("worktree_add", world.home.work, world.worktree, BRANCH, None) in world.git.calls


def test_should_fetch_and_prune_before_the_add_when_the_work_clone_may_lack_the_sha(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    world.target.execute(_claim())

    # Assert
    named = [call[0] for call in world.git.calls]
    assert named == ["fetch", "worktree_prune", "worktree_add"]


def test_should_touch_every_committed_epic_context_when_the_worktree_is_new(tmp_path):
    # Arrange
    world = _world(tmp_path, git=CheckingOutGit(files=(CONTEXT, OTHER_CONTEXT), refs={"HEAD": SHA}))
    contexts = [world.worktree / CONTEXT, world.worktree / OTHER_CONTEXT]

    # Act
    world.target.execute(_claim())

    # Assert
    assert [context.stat().st_mtime > 0 for context in contexts] == [True, True]


def test_should_write_the_worktree_entry_when_the_worktree_is_ready(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    world.target.execute(_claim())

    # Assert
    document = _worktrees(world)
    assert document["updated_at"] == "2026-11-03T08:00:00Z"
    [entry] = document["worktrees"]
    assert entry == {
        "path": str(world.worktree),
        "kind": "story",
        "owner": "lab-1-dev",
        "lab_id": LAB,
        "story_id": STORY,
        "branch": BRANCH,
        "head": SHA,
        "dirty": False,
    }


def test_should_write_no_worktree_entry_when_the_launch_is_refused(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.bus.failures = [
        FactoryError(ErrorCode.SESSION_RUNNING, f"A live process already holds session {'0' * 8}")
    ]

    # Act
    act = lambda: world.target.execute(_claim())

    # Assert
    with pytest.raises(FactoryError):
        act()
    assert _worktrees(world) is None


def test_should_launch_the_labs_dev_agent_in_the_worktree_when_the_worktree_is_ready(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    world.target.execute(_claim())

    # Assert
    [command] = world.bus.commands
    assert (command.agent_id, command.role, command.cwd, command.display_name) == (
        "lab-1-dev",
        Role.DEV,
        world.worktree,
        "Kaveh",
    )
    assert command.story_id == STORY


def test_should_name_the_plan_when_a_first_run_is_dispatched(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    world.target.execute(_claim())

    # Assert
    prompt = world.bus.commands[0].first_prompt
    assert prompt.splitlines()[0] == "Load the factory-dev skill and follow its boot read order."
    assert "`bmad-build-auto`" in prompt
    assert "`### Story 4.3`" in prompt
    assert f"`{EPICS}`" in prompt


def test_should_name_the_quick_folder_and_id_when_a_first_quick_run_is_dispatched(tmp_path):
    # Arrange
    story = _story(story_id="add-login.1", unit="spec-add-login")
    world = _world(
        tmp_path,
        stories=[story],
        flow="quick",
        unit_path=".ai-aftifacts/specs/spec-add-login/SPEC.md",
    )

    # Act
    world.target.execute(DispatchStoryCommand("add-login.1", LAB))

    # Assert
    prompt = world.bus.commands[0].first_prompt
    assert "`.ai-aftifacts/specs/spec-add-login/`" in prompt
    assert "`add-login.1`" in prompt


def test_should_name_the_existing_spec_when_a_later_run_is_dispatched(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.worktree.mkdir(parents=True)
    (world.worktree / ".git").write_text("gitdir: elsewhere\n")
    world.git.branches[world.worktree] = "story/4-3-an-older-slug"
    spec = world.worktree / SPEC
    spec.parent.mkdir(parents=True)
    spec.write_text("---\nstatus: ready-for-dev\n---\n")

    # Act
    world.target.execute(_claim())

    # Assert
    assert world.bus.commands[0].first_prompt.splitlines()[1] == (
        f"Run `bmad-build-auto` on the story spec `{SPEC}`."
    )


def test_should_reuse_the_worktree_when_it_is_on_the_storys_branch(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.worktree.mkdir(parents=True)
    (world.worktree / ".git").write_text("gitdir: elsewhere\n")
    world.git.branches[world.worktree] = "story/4-3-an-older-slug"

    # Act
    presented = world.target.execute(_claim())

    # Assert
    assert presented.to_data()["branch"] == "story/4-3-an-older-slug"
    assert "worktree_add" not in [call[0] for call in world.git.calls]
    assert len(world.bus.commands) == 1


@pytest.mark.parametrize(
    "fetch_failures", [[], [FactoryError(ErrorCode.UNKNOWN, "no network")]], ids=["ok", "fails"]
)
def test_should_fetch_the_claims_commit_and_dispatch_when_the_worktree_is_reused(tmp_path, fetch_failures):
    # Arrange
    world = _world(tmp_path)
    world.worktree.mkdir(parents=True)
    (world.worktree / ".git").write_text("gitdir: elsewhere\n")
    world.git.branches[world.worktree] = BRANCH
    world.git.failures["fetch"] = list(fetch_failures)

    # Act
    world.target.execute(_claim())

    # Assert
    assert [call for call in world.git.calls if call[0] == "fetch"] == [("fetch", world.home.work, "token1")]
    assert len(world.bus.commands) == 1


def test_should_drop_the_park_mark_and_name_the_spec_when_a_parked_story_is_dispatched_again(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.worktree.mkdir(parents=True)
    (world.worktree / ".git").write_text("gitdir: elsewhere\n")
    world.git.branches[world.worktree] = BRANCH
    spec = world.worktree / SPEC
    spec.parent.mkdir(parents=True)
    spec.write_text("---\nstatus: ready-for-dev\n---\n")
    world.snapshots.replace(
        "worktrees.json",
        {
            "updated_at": "2026-11-04T07:00:00Z",
            "worktrees": [
                {
                    "path": str(world.worktree),
                    "kind": "story",
                    "owner": "lab-1-dev",
                    "lab_id": LAB,
                    "story_id": STORY,
                    "branch": BRANCH,
                    "head": SHA,
                    "dirty": False,
                    "parked": True,
                }
            ],
        },
    )

    # Act
    world.target.execute(_claim())

    # Assert
    [entry] = _worktrees(world)["worktrees"]
    assert "parked" not in entry
    assert (entry["path"], entry["branch"], entry["head"]) == (str(world.worktree), BRANCH, SHA)
    assert "worktree_add" not in [call[0] for call in world.git.calls]
    assert world.bus.commands[0].first_prompt.splitlines()[1] == (
        f"Run `bmad-build-auto` on the story spec `{SPEC}`."
    )


def test_should_move_a_leftover_worktree_to_the_trash_when_it_is_on_another_branch(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.worktree.mkdir(parents=True)
    (world.worktree / ".git").write_text("gitdir: elsewhere\n")
    (world.worktree / "half-done.txt").write_text("work\n")
    world.git.branches[world.worktree] = "main"

    # Act
    world.target.execute(_claim())

    # Assert
    trashed = world.home.work / TRASH / "20261103T080000Z" / f"story-{STORY}"
    assert (trashed / "half-done.txt").read_text() == "work\n"
    assert not world.worktree.exists() or world.git.branches[world.worktree] == BRANCH
    assert ("branch_create", world.home.work, f"trash/20261103T080000Z-story-{STORY}", SHA) in world.git.calls
    assert ("worktree_detach", trashed) in world.git.calls
    assert ("worktree_prune", world.home.work) in world.git.calls
    assert ("worktree_add", world.home.work, world.worktree, BRANCH, SHA) in world.git.calls


def test_should_take_the_spec_slug_when_a_leftover_worktree_holds_a_spec(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.worktree.mkdir(parents=True)
    (world.worktree / ".git").write_text("gitdir: elsewhere\n")
    spec = world.worktree / IMPLEMENTATION / "spec-4-3-lab-chosen-slug.md"
    spec.parent.mkdir(parents=True)
    spec.write_text("---\nstatus: ready-for-dev\n---\n")
    world.git.branches[world.worktree] = "main"

    # Act
    presented = world.target.execute(_claim())

    # Assert
    assert presented.to_data()["branch"] == "story/4-3-lab-chosen-slug"


def test_should_refuse_cf999_naming_the_folder_when_the_trash_move_fails(tmp_path, monkeypatch):
    # Arrange
    world = _world(tmp_path)
    world.worktree.mkdir(parents=True)
    (world.worktree / "left-behind.txt").write_text("crash\n")

    def refuse(*arguments):
        raise OSError("the disk is full")

    monkeypatch.setattr("celestia.modules.delivery.usecases.dispatch_story_usecase.shutil.move", refuse)

    # Act
    act = lambda: world.target.execute(_claim())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert (raised.value.error_code, str(world.worktree) in raised.value.message) == (
        ErrorCode.UNKNOWN,
        True,
    )
    assert (world.bus.commands, _worktrees(world)) == ([], None)


def test_should_dispatch_nothing_when_the_plan_spec_is_done(tmp_path):
    # Arrange
    world = _world(tmp_path, stories=[_story(status="done")])

    # Act
    presented = world.target.execute(_claim())

    # Assert
    assert presented.to_data() == {"story_id": STORY, "dispatched": False}
    assert (world.git.calls, world.bus.commands) == ([], [])


def test_should_dispatch_nothing_when_the_worktree_spec_is_done(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.worktree.mkdir(parents=True)
    (world.worktree / ".git").write_text("gitdir: elsewhere\n")
    world.git.branches[world.worktree] = "story/4-3-an-older-slug"
    spec = world.worktree / SPEC
    spec.parent.mkdir(parents=True)
    spec.write_text("---\nstatus: 'done'\n---\n")

    # Act
    presented = world.target.execute(_claim())

    # Assert
    assert (presented.to_data()["dispatched"], world.bus.commands, world.git.calls) == (False, [], [])


def test_should_move_a_leftover_aside_when_its_spec_is_done(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.worktree.mkdir(parents=True)
    (world.worktree / ".git").write_text("gitdir: elsewhere\n")
    world.git.branches[world.worktree] = "main"
    spec = world.worktree / SPEC
    spec.parent.mkdir(parents=True)
    spec.write_text("---\nstatus: 'done'\n---\n")

    # Act
    presented = world.target.execute(_claim())

    # Assert
    trashed = world.home.work / TRASH / "20261103T080000Z" / f"story-{STORY}"
    assert presented.to_data()["dispatched"] is True
    assert (trashed / SPEC).read_text().endswith("status: 'done'\n---\n")
    assert len(world.bus.commands) == 1


def test_should_move_a_leftover_aside_when_it_holds_two_specs(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.worktree.mkdir(parents=True)
    (world.worktree / ".git").write_text("gitdir: elsewhere\n")
    world.git.branches[world.worktree] = "main"
    for name in ("spec-4-3-draft.md", "spec-4-3-real.md"):
        spec = world.worktree / IMPLEMENTATION / name
        spec.parent.mkdir(parents=True, exist_ok=True)
        spec.write_text("---\nstatus: 'ready-for-dev'\n---\n")

    # Act
    presented = world.target.execute(_claim())

    # Assert
    trashed = world.home.work / TRASH / "20261103T080000Z" / f"story-{STORY}"
    assert presented.to_data()["branch"] == "story/4-3-draft"
    assert (trashed / IMPLEMENTATION / "spec-4-3-draft.md").exists()
    assert len(world.bus.commands) == 1


def test_should_refuse_cf411_when_the_plan_lacks_the_story(tmp_path):
    # Arrange
    world = _world(tmp_path)

    # Act
    act = lambda: world.target.execute(DispatchStoryCommand("9-9", LAB))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN_STORY


def test_should_refuse_cf604_when_the_story_has_no_claim_sha(tmp_path):
    # Arrange
    world = _world(tmp_path, claim=None)

    # Act
    act = lambda: world.target.execute(_claim())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert (raised.value.error_code, world.bus.commands) == (ErrorCode.CONFIG_MISSING, [])


def test_should_move_a_folder_with_no_git_to_the_trash_before_the_add(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.worktree.mkdir(parents=True)
    (world.worktree / "left-behind.txt").write_text("crash\n")

    # Act
    world.target.execute(_claim())

    # Assert
    trashed = world.home.work / TRASH / "20261103T080000Z" / f"story-{STORY}"
    assert (trashed / "left-behind.txt").read_text() == "crash\n"
    assert ("worktree_add", world.home.work, world.worktree, BRANCH, SHA) in world.git.calls


def test_should_move_a_detached_leftover_with_its_history_when_it_holds_uncommitted_work(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.worktree.mkdir(parents=True)
    (world.worktree / ".git").write_text("gitdir: elsewhere\n")
    (world.worktree / "uncommitted.txt").write_text("still work\n")
    world.git.branches[world.worktree] = None

    # Act
    world.target.execute(_claim())

    # Assert
    trashed = world.home.work / TRASH / "20261103T080000Z" / f"story-{STORY}"
    named = [call[0] for call in world.git.calls]
    assert (trashed / "uncommitted.txt").read_text() == "still work\n"
    assert world.git.refs[f"refs/heads/trash/20261103T080000Z-story-{STORY}"] == SHA
    assert not (trashed / ".git").exists()
    assert named.index("branch_create") < named.index("worktree_move")
    assert named.index("worktree_move") < named.index("worktree_prune")
    assert ("worktree_move", world.home.work, world.worktree, trashed) in world.git.calls


def test_should_keep_both_trashes_when_two_leftovers_move_in_one_second(tmp_path):
    # Arrange
    world = _world(tmp_path)
    first = world.home.work / TRASH / "20261103T080000Z" / f"story-{STORY}"
    first.mkdir(parents=True)
    (first / "older.txt").write_text("older work\n")
    world.worktree.mkdir(parents=True)
    (world.worktree / ".git").write_text("gitdir: elsewhere\n")
    (world.worktree / "newer.txt").write_text("newer work\n")
    world.git.branches[world.worktree] = "main"

    # Act
    world.target.execute(_claim())

    # Assert
    second = world.home.work / TRASH / "20261103T080000Z" / f"story-{STORY}-2"
    assert (first / "older.txt").read_text() == "older work\n"
    assert (second / "newer.txt").read_text() == "newer work\n"
    assert (
        "branch_create",
        world.home.work,
        f"trash/{second.parent.name}-{second.name}",
        SHA,
    ) in world.git.calls
    assert ("worktree_detach", second) in world.git.calls


def test_should_leave_no_branch_and_no_worktree_when_the_launch_is_refused_for_a_live_name(tmp_path):
    # Arrange
    git = CheckingOutGit(files=(CONTEXT,), refs={"HEAD": SHA, "refs/remotes/origin/main": SHA})
    world = _world(tmp_path, stories=[_story(kind="setup")], git=git)
    branch = f"setup/{TITLE.casefold().replace(' ', '-')}"
    world.bus.failures = [FactoryError(ErrorCode.NAME_TAKEN, "Another live session is named Xiangling")]

    # Act
    act = lambda: world.target.execute(_claim())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.NAME_TAKEN
    assert f"refs/heads/{branch}" not in world.git.refs
    assert world.worktree.exists() is False
    assert _worktrees(world) is None


def test_should_refuse_before_any_git_step_when_the_lab_dev_holds_another_story(tmp_path):
    # Arrange
    session = make_session("lab-1-dev", Role.DEV, "s-dev", 48211, story_id="4-9")
    world = _world(tmp_path, sessions=[session], locks=FakeLocks(held={"s-dev"}))

    # Act
    act = lambda: world.target.execute(_claim())

    # Assert
    with pytest.raises(DispatchHeld) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_RUNNING
    assert "4-9" in raised.value.message and STORY in raised.value.message
    assert (world.git.calls, world.bus.commands) == ([], [])


def test_should_dispatch_the_setup_story_when_the_lab_dev_has_ended(tmp_path):
    # Arrange
    session = make_session("lab-1-dev", Role.DEV, "s-dev", 48211, story_id="4-9")
    git = CheckingOutGit(files=(CONTEXT,), refs={"HEAD": SHA, "refs/remotes/origin/main": SHA})
    world = _world(tmp_path, stories=[_story(kind="setup")], git=git, sessions=[session])

    # Act
    presented = world.target.execute(_claim())

    # Assert
    assert presented.to_data()["dispatched"] is True


def test_should_delete_a_recorded_branch_when_its_worktree_was_absent_and_the_launch_fails(tmp_path):
    # Arrange: the branch and its record predate this attempt, but the folder is gone.
    branch = f"setup/{TITLE.casefold().replace(' ', '-')}"
    git = CheckingOutGit(
        files=(CONTEXT,),
        refs={"HEAD": SHA, "refs/remotes/origin/main": SHA, f"refs/heads/{branch}": OTHER_SHA},
    )
    world = _world(tmp_path, stories=[_story(kind="setup")], git=git)
    world.snapshots.replace(
        "worktrees.json",
        {"worktrees": [{"path": str(world.worktree), "kind": "setup", "story_id": STORY, "branch": branch}]},
    )
    world.bus.failures = [FactoryError(ErrorCode.NAME_TAKEN, "Another live session is named Xiangling")]

    # Act
    act = lambda: world.target.execute(_claim())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.NAME_TAKEN
    assert ("worktree_remove", world.worktree) in world.git.calls
    assert f"refs/heads/{branch}" not in world.git.refs
    RefreshWorktreesUseCase(world.git, world.snapshots, world.records).execute()
    presented = world.target.execute(_claim())
    assert presented.to_data()["dispatched"] is True


def test_should_keep_the_record_when_the_worktree_removal_fails(tmp_path):
    # Arrange: a new branch whose Story record already exists; the removal refuses.
    branch = f"setup/{TITLE.casefold().replace(' ', '-')}"
    git = CheckingOutGit(files=(CONTEXT,), refs={"HEAD": SHA, "refs/remotes/origin/main": SHA})
    world = _world(tmp_path, stories=[_story(kind="setup")], git=git)
    world.snapshots.replace(
        "worktrees.json",
        {"worktrees": [{"path": str(world.worktree), "kind": "setup", "story_id": STORY, "branch": branch}]},
    )
    git.failures["worktree_remove"] = [FactoryError(ErrorCode.UNKNOWN, "the worktree is locked")]
    world.bus.failures = [FactoryError(ErrorCode.NAME_TAKEN, "Another live session is named Xiangling")]

    # Act
    act = lambda: world.target.execute(_claim())

    # Assert
    with pytest.raises(FactoryError):
        act()
    assert f"refs/heads/{branch}" in world.git.refs
    [entry] = _worktrees(world)["worktrees"]
    assert entry["branch"] == branch


def test_should_dispatch_the_setup_story_again_when_a_reused_launch_fails_once(tmp_path):
    # Arrange: the branch, its record and its worktree all predate this attempt.
    branch = f"setup/{TITLE.casefold().replace(' ', '-')}"
    git = CheckingOutGit(files=(CONTEXT,), refs={"HEAD": SHA, "refs/remotes/origin/main": SHA})
    world = _world(tmp_path, stories=[_story(kind="setup")], git=git)
    world.worktree.mkdir(parents=True)
    (world.worktree / ".git").write_text("gitdir: elsewhere\n")
    git.branches[world.worktree] = branch
    world.snapshots.replace(
        "worktrees.json",
        {"worktrees": [{"path": str(world.worktree), "kind": "setup", "story_id": STORY, "branch": branch}]},
    )
    world.bus.failures = [FactoryError(ErrorCode.NAME_TAKEN, "Another live session is named Xiangling")]

    # Act
    act = lambda: world.target.execute(_claim())

    # Assert
    with pytest.raises(FactoryError):
        act()
    [entry] = _worktrees(world)["worktrees"]
    assert entry["branch"] == branch
    presented = world.target.execute(_claim())
    assert presented.to_data()["dispatched"] is True


def test_should_delete_the_branch_when_worktree_add_fails_after_creating_it(tmp_path):
    # Arrange: git creates the ref and then refuses the folder.
    class PartialAddGit(CheckingOutGit):
        def worktree_add(self, path, worktree, branch, start):
            self._call("worktree_add", path, worktree, branch, start)
            if start is not None:
                self.refs[f"refs/heads/{branch}"] = start
            raise FactoryError(ErrorCode.UNKNOWN, "the disk is full")

    branch = f"setup/{TITLE.casefold().replace(' ', '-')}"
    git = PartialAddGit(files=(CONTEXT,), refs={"HEAD": SHA, "refs/remotes/origin/main": SHA})
    world = _world(tmp_path, stories=[_story(kind="setup")], git=git)

    # Act
    act = lambda: world.target.execute(_claim())

    # Assert
    with pytest.raises(FactoryError):
        act()
    assert f"refs/heads/{branch}" not in world.git.refs
    assert ("worktree_remove", world.worktree) in world.git.calls
    assert ("branch_delete", world.home.work, branch) in world.git.calls


def test_should_remove_the_setup_worktree_when_the_launch_fails_after_the_spec_copy(tmp_path):
    # Arrange
    origin = make_origin(tmp_path)
    main = run_git("rev-parse", "main", cwd=origin).strip()
    text = "---\nstatus: 'ready-for-dev'\n---\n\n# Set the toolchain\n"
    push_change(origin, "staging", SPEC, text, tmp_path / "staging-change", start="main")
    world = _world(tmp_path, stories=[_story(kind="setup")], git=GitCliApi(), claim=main)
    world.git.clone(str(origin), world.home.work, "token")
    branch = f"setup/{TITLE.casefold().replace(' ', '-')}"
    world.bus.failures = [FactoryError(ErrorCode.NAME_TAKEN, "Another live session is named Xiangling")]

    # Act
    act = lambda: world.target.execute(_claim())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.NAME_TAKEN
    assert (world.worktree / SPEC).exists() is False
    assert run_git("branch", "--list", branch, cwd=world.home.work).strip() == ""


def test_should_refuse_cf602_naming_the_session_when_a_live_dev_holds_the_story(tmp_path):
    # Arrange
    session = make_session("lab-1-dev", Role.DEV, "s-dev", 48211, story_id=STORY)
    world = _world(tmp_path, sessions=[session], locks=FakeLocks(held={"s-dev"}))
    world.worktree.mkdir(parents=True)
    (world.worktree / ".git").write_text("gitdir: elsewhere\n")
    world.git.branches[world.worktree] = "main"

    # Act
    act = lambda: world.target.execute(_claim())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_RUNNING
    assert "s-dev" in raised.value.message
    assert not (world.home.work / TRASH).exists()
    assert (world.bus.commands, world.git.calls) == ([], [])


def test_should_refuse_cf602_when_a_live_dev_with_no_story_id_holds_the_lab(tmp_path):
    # Arrange
    session = make_session("lab-1-dev", Role.DEV, "s-dev", 48211)
    world = _world(tmp_path, sessions=[session], locks=FakeLocks(held={"s-dev"}))

    # Act
    act = lambda: world.target.execute(_claim())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_RUNNING
    assert (world.bus.commands, world.git.calls) == ([], [])


def test_should_forget_the_storys_entry_when_the_worktree_add_fails_after_the_trash(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.snapshots.replace(
        "worktrees.json",
        {
            "updated_at": "2026-11-02T09:00:00Z",
            "worktrees": [
                {
                    "path": str(world.worktree),
                    "kind": "story",
                    "owner": "lab-1-dev",
                    "lab_id": LAB,
                    "story_id": STORY,
                    "branch": BRANCH,
                    "head": OTHER_SHA,
                    "dirty": False,
                },
                {
                    "path": "/elsewhere/staging",
                    "kind": "staging",
                    "branch": "staging",
                    "head": SHA,
                    "dirty": False,
                },
            ],
        },
    )
    world.worktree.mkdir(parents=True)
    (world.worktree / "left-behind.txt").write_text("crash\n")
    world.git.failures["worktree_add"] = [FactoryError(ErrorCode.UNKNOWN, "the branch is locked")]

    # Act
    act = lambda: world.target.execute(_claim())

    # Assert
    with pytest.raises(FactoryError):
        act()
    assert (world.home.work / TRASH).exists()
    assert [entry["path"] for entry in _worktrees(world)["worktrees"]] == ["/elsewhere/staging"]


def test_should_keep_one_entry_when_the_story_is_recorded_at_another_labs_path(tmp_path):
    # Arrange
    world = _world(tmp_path)
    other_path = world.home.work / "lab-2" / f"story-{STORY}"
    world.snapshots.replace(
        "worktrees.json",
        {
            "updated_at": "2026-11-02T09:00:00Z",
            "worktrees": [
                {
                    "path": str(other_path),
                    "kind": "story",
                    "owner": "lab-2-dev",
                    "lab_id": "lab-2",
                    "story_id": STORY,
                    "branch": BRANCH,
                    "head": OTHER_SHA,
                    "dirty": False,
                }
            ],
        },
    )

    # Act
    world.target.execute(_claim())

    # Assert
    [entry] = _worktrees(world)["worktrees"]
    assert (entry["path"], entry["lab_id"]) == (str(world.worktree), LAB)


def test_should_drop_the_other_labs_entry_when_the_launch_is_refused(tmp_path):
    # Arrange
    world = _world(tmp_path)
    other_path = world.home.work / "lab-2" / f"story-{STORY}"
    world.snapshots.replace(
        "worktrees.json",
        {
            "updated_at": "2026-11-02T09:00:00Z",
            "worktrees": [
                {
                    "path": str(other_path),
                    "kind": "story",
                    "owner": "lab-2-dev",
                    "lab_id": "lab-2",
                    "story_id": STORY,
                    "branch": BRANCH,
                    "head": OTHER_SHA,
                    "dirty": False,
                }
            ],
        },
    )
    world.bus.failures = [FactoryError(ErrorCode.CONFIG_MISSING, "settings/dev.json is missing")]

    # Act
    act = lambda: world.target.execute(_claim())

    # Assert
    with pytest.raises(FactoryError):
        act()
    assert _worktrees(world)["worktrees"] == []


def test_should_keep_the_other_entry_and_drop_the_storys_when_the_launch_is_refused(tmp_path):
    # Arrange
    world = _world(tmp_path)
    stale = world.home.work / LAB / f"story-{STORY}"
    world.snapshots.replace(
        "worktrees.json",
        {
            "updated_at": "2026-11-02T09:00:00Z",
            "worktrees": [
                {
                    "path": str(stale),
                    "kind": "story",
                    "owner": "lab-1-dev",
                    "lab_id": LAB,
                    "story_id": STORY,
                    "branch": BRANCH,
                    "head": OTHER_SHA,
                    "dirty": False,
                },
                {
                    "path": "/elsewhere/staging",
                    "kind": "staging",
                    "branch": "staging",
                    "head": SHA,
                    "dirty": False,
                },
            ],
        },
    )
    world.bus.failures = [FactoryError(ErrorCode.CONFIG_MISSING, "settings/dev.json is missing")]

    # Act
    act = lambda: world.target.execute(_claim())

    # Assert
    with pytest.raises(FactoryError):
        act()
    assert [entry["path"] for entry in _worktrees(world)["worktrees"]] == ["/elsewhere/staging"]


def test_should_free_the_story_branch_and_keep_the_trash_history_when_a_real_leftover_moves(tmp_path):
    # Arrange
    origin = make_origin(tmp_path)
    sha = run_git("rev-parse", "main", cwd=origin).strip()
    world = _world(tmp_path, git=GitCliApi(), claim=sha)
    world.git.clone(str(origin), world.home.work, "token")
    world.git.worktree_add(world.home.work, world.worktree, "topic", "origin/main")
    (world.worktree / "old-work.txt").write_text("old\n")
    run_git("add", "old-work.txt", cwd=world.worktree)
    run_git("commit", "--quiet", "-m", "old work", cwd=world.worktree)
    (world.worktree / "uncommitted.txt").write_text("still work\n")
    trashed = world.home.work / TRASH / "20261103T080000Z" / f"story-{STORY}"
    trash_branch = f"trash/{trashed.parent.name}-{trashed.name}"

    # Act
    world.target.execute(_claim())

    # Assert
    assert (trashed / "uncommitted.txt").read_text() == "still work\n"
    assert run_git("log", "--format=%s", "-1", trash_branch, cwd=world.home.work).strip() == "old work"
    assert str(trashed) not in run_git("worktree", "list", "--porcelain", cwd=world.home.work)
    assert world.git.current_branch(world.worktree) == BRANCH
    world.git.worktree_add(world.home.work, world.home.work / "again", "topic", None)
    assert (world.home.work / "again" / "old-work.txt").read_text() == "old\n"


def test_should_free_the_story_branch_when_the_copy_fallback_takes_the_leftover(tmp_path, monkeypatch):
    # Arrange
    origin = make_origin(tmp_path)
    sha = run_git("rev-parse", "main", cwd=origin).strip()
    world = _world(tmp_path, git=GitCliApi(), claim=sha)
    world.git.clone(str(origin), world.home.work, "token")
    world.git.worktree_add(world.home.work, world.worktree, "topic", "origin/main")
    (world.worktree / "old-work.txt").write_text("old\n")
    run_git("add", "old-work.txt", cwd=world.worktree)
    run_git("commit", "--quiet", "-m", "old work", cwd=world.worktree)
    (world.worktree / "uncommitted.txt").write_text("still work\n")
    trash_branch = f"trash/20261103T080000Z-story-{STORY}"

    def refuse(*arguments):
        raise OSError("the target is on another filesystem")

    monkeypatch.setattr(world.git, "worktree_move", refuse)

    # Act
    world.target.execute(_claim())

    # Assert
    trashed = world.home.work / TRASH / "20261103T080000Z" / f"story-{STORY}"
    assert (trashed / "uncommitted.txt").read_text() == "still work\n"
    assert run_git("log", "--format=%s", "-1", trash_branch, cwd=world.home.work).strip() == "old work"
    assert str(trashed) not in run_git("worktree", "list", "--porcelain", cwd=world.home.work)
    world.git.worktree_add(world.home.work, world.home.work / "again", "topic", None)
    assert (world.home.work / "again" / "old-work.txt").read_text() == "old\n"


def test_should_refuse_cf610_naming_both_files_when_the_worktree_holds_two_specs(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.worktree.mkdir(parents=True)
    (world.worktree / ".git").write_text("gitdir: elsewhere\n")
    world.git.branches[world.worktree] = "story/4-3-an-older-slug"
    draft = world.worktree / IMPLEMENTATION / "spec-4-3-draft.md"
    real = world.worktree / IMPLEMENTATION / "spec-4-3-real.md"
    for spec in (draft, real):
        spec.parent.mkdir(parents=True, exist_ok=True)
        spec.write_text("---\nstatus: 'ready-for-dev'\n---\n")

    # Act
    act = lambda: world.target.execute(_claim())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.PLAN_INVALID
    assert "spec-4-3-draft.md" in raised.value.message
    assert "spec-4-3-real.md" in raised.value.message
    assert "keep one" in raised.value.message


def test_should_keep_the_other_worktrees_when_the_document_already_holds_them(tmp_path):
    # Arrange
    world = _world(tmp_path)
    world.snapshots.replace(
        "worktrees.json",
        {
            "updated_at": "2026-11-02T09:00:00Z",
            "worktrees": [
                {
                    "path": "/elsewhere/staging",
                    "kind": "staging",
                    "branch": "staging",
                    "head": SHA,
                    "dirty": False,
                }
            ],
        },
    )

    # Act
    world.target.execute(_claim())

    # Assert
    assert [entry["path"] for entry in _worktrees(world)["worktrees"]] == [
        "/elsewhere/staging",
        str(world.worktree),
    ]


def test_should_reuse_the_setup_worktree_when_the_title_changed_after_claim(tmp_path):
    # Arrange
    old = "setup/old-title"
    git = CheckingOutGit(files=(CONTEXT,), refs={"HEAD": SHA, "refs/remotes/origin/main": SHA})
    world = _world(tmp_path, stories=[_story(kind="setup")], git=git)
    git.branches[world.worktree] = old
    world.snapshots.replace(
        "worktrees.json",
        {"worktrees": [{"path": str(world.worktree), "kind": "setup", "story_id": STORY, "branch": old}]},
    )

    # Act
    presented = world.target.execute(_claim())

    # Assert
    assert presented.to_data()["branch"] == old
    assert not any(call[0] in ("worktree_add", "worktree_move") for call in git.calls)
    [entry] = _worktrees(world)["worktrees"]
    assert (entry["kind"], entry["branch"]) == ("setup", old)


def test_should_refuse_a_second_setup_story_when_a_recorded_branch_already_names_the_slug(tmp_path):
    # Arrange
    first = _story(story_id="4-3", kind="setup", title="Set the stack commands")
    second = _story(story_id="4-4", kind="setup")
    world = _world(tmp_path, stories=[first, second], claim=None)
    taken = f"setup/{TITLE.casefold().replace(' ', '-')}"
    world.snapshots.replace(
        "worktrees.json",
        {
            "worktrees": [
                {"path": "/home/work/lab-1/story-4-3", "kind": "setup", "story_id": "4-3", "branch": taken}
            ]
        },
    )

    # Act
    act = lambda: world.target.execute(DispatchStoryCommand("4-4", LAB))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.PLAN_INVALID
    assert "4-3" in raised.value.message and "4-4" in raised.value.message
    assert not any(call[0] == "worktree_add" for call in world.git.calls)


def test_should_add_the_story_worktree_from_the_claim_sha_when_a_fix_story_is_claimed(tmp_path):
    # Arrange
    world = _world(tmp_path, stories=[_story(kind="fix")])

    # Act
    presented = world.target.execute(_claim())

    # Assert
    assert presented.to_data()["branch"] == BRANCH
    assert ("worktree_add", world.home.work, world.worktree, BRANCH, SHA) in world.git.calls
    [entry] = _worktrees(world)["worktrees"]
    assert entry["kind"] == "story"


def test_should_dispatch_a_setup_story_when_worktrees_json_is_malformed(tmp_path, caplog):
    # Arrange
    git = CheckingOutGit(files=(CONTEXT,), refs={"HEAD": SHA, "refs/remotes/origin/main": SHA})
    world = _world(tmp_path, stories=[_story(kind="setup")], git=git)
    (tmp_path / "factory" / "worktrees.json").write_text("[]")

    # Act
    presented = world.target.execute(_claim())

    # Assert
    assert presented.to_data()["dispatched"] is True
    assert any(call[0] == "worktree_add" for call in git.calls)
    warnings = [record for record in caplog.records if "worktrees.json" in record.getMessage()]
    assert len(warnings) == 1


class FlakySnapshots:
    """A snapshot store whose first read fails, then answers the document it already holds."""

    def __init__(self, document):
        self.document = dict(document)
        self.reads = 0

    def read(self, name):
        self.reads += 1
        if self.reads == 1:
            raise OSError("busy")
        return dict(self.document)

    def replace(self, name, document):
        self.document = dict(document)


def test_should_dispatch_when_the_worktrees_field_is_malformed(tmp_path):
    # Arrange
    git = CheckingOutGit(files=(CONTEXT,), refs={"HEAD": SHA, "refs/remotes/origin/main": SHA})
    world = _world(tmp_path, stories=[_story(kind="setup")], git=git)
    world.snapshots.replace("worktrees.json", {"worktrees": None})

    # Act
    presented = world.target.execute(_claim())

    # Assert
    assert presented.to_data()["dispatched"] is True
    [entry] = _worktrees(world)["worktrees"]
    assert entry["story_id"] == STORY


def test_should_keep_other_entries_when_the_first_worktrees_read_is_transient(tmp_path):
    # Arrange
    other = {
        "path": "/home/work/lab-2/story-9-9",
        "kind": "setup",
        "story_id": "9-9",
        "branch": "setup/other",
    }
    snapshots = FlakySnapshots({"worktrees": [other]})
    git = CheckingOutGit(files=(CONTEXT,), refs={"HEAD": SHA, "refs/remotes/origin/main": SHA})
    world = _world(tmp_path, stories=[_story(kind="setup")], git=git, snapshots=snapshots)

    # Act
    world.target.execute(_claim())

    # Assert
    paths = {entry["path"] for entry in _worktrees(world)["worktrees"]}
    assert paths == {other["path"], str(world.worktree)}


def test_should_refuse_a_setup_story_when_its_branch_exists_with_no_record(tmp_path):
    # Arrange
    branch = f"setup/{TITLE.casefold().replace(' ', '-')}"
    git = CheckingOutGit(
        files=(CONTEXT,),
        refs={"HEAD": SHA, "refs/remotes/origin/main": SHA, f"refs/heads/{branch}": OTHER_SHA},
    )
    world = _world(tmp_path, stories=[_story(kind="setup")], git=git)

    # Act
    act = lambda: world.target.execute(_claim())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.PLAN_INVALID
    assert branch in raised.value.message
    assert not any(call[0] == "worktree_add" for call in git.calls)
