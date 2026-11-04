"""Story 4.5: `ReadBuildResultUseCase` reads one Story's build from files and reports it (AD-6).

The hook path (`hook.stop`) reads one Dev Agent session's Story, the loop path reads every `building` run
whose session is gone, and run evidence leaves the worktree for `.factory/runs/<story-id>/`.
"""

from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import pytest

from celestia.modules.control.usecases.fakes import FakeBus, FakeLocks
from celestia.modules.delivery.usecases.fakes import FakeRecords
from celestia.modules.delivery.usecases.read_build_result_usecase import ReadBuildResultUseCase
from celestia.modules.publishing.usecases.fakes import FakeGit
from celestia.modules.sessions.commands.stop_session_command import StopSessionCommand
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.modules.sessions.usecases.fakes import FakeProcess, FakeRegistry
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

STORY = "4-5"
OTHER = "4-6"
LAB = "lab-1"
DEV_ID = "lab-1-dev"
SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
BASELINE = "0a1b2c3d4e5f60718293a4b5c6d7e8f901234567"
HEAD = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
NOW = datetime(2026, 11, 3, 8, 0, tzinfo=UTC)
ARTIFACTS = ".ai-aftifacts/implementation-artifacts"
SPEC = f"{ARTIFACTS}/spec-4-5-build.md"
SECOND_SPEC = f"{ARTIFACTS}/spec-4-5-second.md"
RUN_LOG = f"runs/{STORY}/state.jsonl"
DM_INBOX = "agents/delivery-manager/inbox.jsonl"
RESULT = "run.build-result"


class WindowRecords(FakeRecords):
    """`FakeRecords` that answers the run logs `log_paths` names and the records of one path."""

    def __init__(self, runs=None):
        super().__init__()
        self.runs = dict(runs or {})
        self.paths.update({path: list(records) for path, records in self.runs.items()})

    def log_paths(self, pattern):
        return list(self.runs)

    def records(self, path):
        return list(self.paths.get(path, ()))


class RetryRecords(WindowRecords):
    """A store that raises `CF104` on a repeated id and answers the log as the first read saw it."""

    def __init__(self, runs=None):
        super().__init__(runs)
        self.seen = {path: list(records) for path, records in self.runs.items()}

    def records(self, path):
        return list(self.seen.get(path, ()))

    def append(self, path, record):
        if self._first.get((path, record.request_id)) is not None:
            raise FactoryError(ErrorCode.REQUEST_ID_REUSED, f"{path}: {record.request_id} was reused")
        return super().append(path, record)


@dataclass
class Case:
    target: ReadBuildResultUseCase
    records: WindowRecords
    bus: FakeBus
    worktree: Path

    def results(self, path=RUN_LOG):
        return [record for record in self.records.paths[path] if record.kind == RESULT]


def _move(state, story_id=STORY, lab_id=LAB, sha=None, lab_loop=None):
    fields = {"story_id": story_id, "from": None, "to": state, "lab_id": lab_id}
    if sha is not None:
        fields["sha"] = sha
    if lab_loop is not None:
        fields["lab_loop"] = lab_loop
    return Record.create("delivery-manager", "run.state-changed", f"seed:{story_id}:{state}", fields, NOW)


def _worktree(tmp_path, story_id=STORY, lab_id=LAB, status="in-review", names=(SPEC,), evidence=()):
    """A Story worktree with one spec, and the evidence files a Lab run leaves untracked."""
    root = tmp_path / "home" / "work" / lab_id / f"story-{story_id}"
    for name in names:
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(_spec_text(status), encoding="utf-8")
    for name in evidence:
        (root / ARTIFACTS / name).write_text("x\n", encoding="utf-8")
    return root


def _spec_text(status):
    return f"---\nstatus: '{status}'\n---\n"


def _files(names=(SPEC,), status="in-review", head=HEAD):
    """The text each spec holds in the commit `head`, keyed as `FakeGit.file_at` reads it."""
    return {f"{head}:{name}": _spec_text(status) for name in names}


def _read_git(head=HEAD, changed=(SPEC,), files=None, **given):
    """The git a read sees: a worktree branch at `head`, whose specs the commit also holds."""
    if files is None:
        files = _files(head=head)
    return FakeGit(refs={"HEAD": head}, changed=changed, files=files, **given)


def _case(
    tmp_path,
    runs,
    sessions=(),
    locks=None,
    process=None,
    git=None,
    story_id=STORY,
    lab_id=LAB,
    status="in-review",
    names=(SPEC,),
    evidence=(),
):
    records = WindowRecords(runs)
    bus = FakeBus()
    target = ReadBuildResultUseCase(
        records,
        FakeRegistry(sessions),
        git or _read_git(files=_files(names, status)),
        locks or FakeLocks(),
        process or FakeProcess(),
        bus,
        FactoryHome(tmp_path / "home"),
        lambda: NOW,
    )
    worktree = _worktree(tmp_path, story_id, lab_id, status, names, evidence)
    return Case(target, records, bus, worktree)


def _dev(tmp_path, runs=None, **changes):
    """The hook path's usual state: a Dev Agent session over a `building` run and a flipped spec."""
    session = make_session(DEV_ID, Role.DEV, SESSION, 48211, story_id=STORY)
    runs = runs or {RUN_LOG: [_move("claimed", sha=BASELINE), _move("building")]}
    return _case(tmp_path, runs, sessions=[session], **changes)


def test_should_write_one_in_review_result_when_the_dev_agent_stops(tmp_path):
    # Arrange
    case = _dev(tmp_path)

    # Act
    answer = case.target.execute(SESSION)

    # Assert
    [result] = case.results()
    assert result.request_id == f"runner:build:{STORY}:{HEAD[:12]}:0"
    assert result.fields["status"] == "in-review"
    assert result.fields["spec_path"] == SPEC
    assert (result.fields["head"], result.fields["baseline_revision"]) == (HEAD, BASELINE)
    assert result.fields["dirty"] is False
    assert "reason" not in result.fields
    assert answer.to_data() == {}


def test_should_write_a_blocked_result_when_the_spec_never_flipped(tmp_path):
    # Arrange
    case = _dev(tmp_path, status="in-progress")

    # Act
    case.target.execute(SESSION)

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["reason"]) == (
        "blocked",
        "status stayed in-progress: no flip to in-review",
    )


def test_should_write_a_blocked_result_when_the_branch_adds_a_second_spec(tmp_path):
    # Arrange
    case = _dev(
        tmp_path,
        names=(SPEC, SECOND_SPEC),
        git=_read_git(
            changed=(SPEC, SECOND_SPEC),
            files=_files((SPEC, SECOND_SPEC)),
        ),
    )

    # Act
    case.target.execute(SESSION)

    # Assert
    [result] = case.results()
    assert result.fields["status"] == "blocked"
    assert f"{SPEC}, {SECOND_SPEC}" in result.fields["reason"]


def test_should_write_a_blocked_result_when_the_commit_holds_a_second_spec_the_worktree_lost(tmp_path):
    # Arrange
    case = _dev(tmp_path, git=_read_git(files=_files((SPEC, SECOND_SPEC))))

    # Act
    case.target.execute(SESSION)

    # Assert
    [result] = case.results()
    assert result.fields["status"] == "blocked"
    assert f"{SPEC}, {SECOND_SPEC}" in result.fields["reason"]


def test_should_read_a_spec_the_worktree_deleted_when_the_commit_still_holds_it(tmp_path):
    # Arrange
    case = _dev(tmp_path, names=(), git=_read_git(files=_files((SPEC,))))

    # Act
    case.target.execute(SESSION)

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["spec_path"]) == ("in-review", SPEC)


def test_should_ignore_a_draft_spec_the_worktree_never_committed(tmp_path):
    # Arrange
    draft = f"{ARTIFACTS}/spec-4-5-draft.md"
    case = _dev(tmp_path, names=(SPEC, draft), git=_read_git(files=_files((SPEC,))))

    # Act
    case.target.execute(SESSION)

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["spec_path"]) == ("in-review", SPEC)


def test_should_write_a_blocked_result_when_the_branch_changes_a_ticket_tree_file(tmp_path):
    # Arrange
    sprint = f"{ARTIFACTS}/sprint-status.yaml"
    case = _dev(tmp_path, git=_read_git(changed=(SPEC, sprint)))

    # Act
    case.target.execute(SESSION)

    # Assert
    [result] = case.results()
    assert result.fields["status"] == "blocked"
    assert sprint in result.fields["reason"]


def test_should_write_nothing_when_the_turn_committed_nothing_and_flipped_nothing(tmp_path):
    # Arrange
    case = _dev(
        tmp_path,
        status="in-progress",
        git=_read_git(head=BASELINE, changed=(), files=_files(head=BASELINE, status="in-progress")),
    )

    # Act
    answer = case.target.execute(SESSION)

    # Assert
    assert (case.results(), case.bus.commands, answer.to_data()) == ([], [], {})


def test_should_write_a_blocked_result_when_the_spec_says_blocked_at_the_claim_commit(tmp_path):
    # Arrange
    case = _dev(
        tmp_path,
        status="blocked",
        git=_read_git(head=BASELINE, changed=(), files=_files(head=BASELINE, status="blocked")),
    )

    # Act
    case.target.execute(SESSION)

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["head"]) == ("blocked", BASELINE)
    assert result.fields["reason"] == "status stayed blocked: no flip to in-review"


def test_should_write_an_in_review_result_when_the_flip_is_committed(tmp_path):
    # Arrange
    case = _dev(tmp_path, status="in-progress", git=_read_git(files=_files(status="in-review")))

    # Act
    case.target.execute(SESSION)

    # Assert
    [result] = case.results()
    assert result.fields["status"] == "in-review"


def test_should_write_a_blocked_result_when_the_flip_is_not_committed(tmp_path):
    # Arrange
    case = _dev(
        tmp_path,
        git=_read_git(files=_files(status="in-progress"), changes=[(SPEC, False, False)]),
    )

    # Act
    case.target.execute(SESSION)

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["reason"]) == (
        "blocked",
        "status stayed in-progress: no flip to in-review",
    )
    assert result.fields["dirty"] is True


def test_should_write_a_blocked_result_when_the_branch_commits_the_run_evidence(tmp_path):
    # Arrange
    evidence = f"{ARTIFACTS}/bmad-build-auto-result-1.md"
    case = _dev(tmp_path, git=_read_git(changed=(SPEC, evidence)))

    # Act
    case.target.execute(SESSION)

    # Assert
    [result] = case.results()
    assert (result.fields["status"], evidence in result.fields["reason"]) == ("blocked", True)


def test_should_wake_the_dm_and_end_the_dev_agent_when_the_result_is_blocked(tmp_path):
    # Arrange
    case = _dev(tmp_path, status="in-progress")

    # Act
    case.target.execute(SESSION)

    # Assert
    [result] = case.results()
    assert result.fields["status"] == "blocked"
    assert case.bus.commands == [
        WakeAgentCommand("delivery-manager", "build-result"),
        StopSessionCommand(DEV_ID, "story-end"),
    ]


def test_should_name_the_reason_in_the_dm_item_when_the_result_is_blocked(tmp_path):
    # Arrange
    case = _dev(tmp_path, status="in-progress")

    # Act
    case.target.execute(SESSION)

    # Assert
    [item] = case.records.paths[DM_INBOX]
    assert item.fields["summary"] == (
        f"Story {STORY} build result: blocked; status stayed in-progress: no flip to in-review"
    )


def test_should_ring_the_dm_with_one_build_result_item_when_the_result_is_written(tmp_path):
    # Arrange
    case = _dev(tmp_path)

    # Act
    case.target.execute(SESSION)

    # Assert
    [item] = case.records.paths[DM_INBOX]
    assert (item.fields["to"], item.fields["item"]) == ("delivery-manager", "build-result")
    assert item.fields["summary"] == f"Story {STORY} build result: in-review"
    assert item.fields["ref"] == case.results()[0].id


def test_should_wake_the_dm_and_end_the_dev_agent_when_the_result_is_written(tmp_path):
    # Arrange
    case = _dev(tmp_path)

    # Act
    case.target.execute(SESSION)

    # Assert
    assert case.bus.commands == [
        WakeAgentCommand("delivery-manager", "build-result"),
        StopSessionCommand(DEV_ID, "story-end"),
    ]


def test_should_move_the_run_evidence_out_of_the_worktree_when_the_result_is_read(tmp_path):
    # Arrange
    case = _dev(tmp_path, evidence=("bmad-build-auto-result-1.md", "intent-gap.patch"))

    # Act
    case.target.execute(SESSION)

    # Assert
    kept = FactoryHome(tmp_path / "home").factory_root / "runs" / STORY
    assert sorted(path.name for path in kept.iterdir()) == [
        "bmad-build-auto-result-1.md",
        "intent-gap.patch",
    ]
    assert not (case.worktree / ARTIFACTS / "bmad-build-auto-result-1.md").exists()
    [result] = case.results()
    assert result.fields["evidence"] == [
        f"runs/{STORY}/bmad-build-auto-result-1.md",
        f"runs/{STORY}/intent-gap.patch",
    ]


def test_should_read_git_status_after_the_evidence_leaves_when_the_result_is_read(tmp_path):
    # Arrange
    class WatchingGit(FakeGit):
        """`status` fails while the run's own result file still sits in the worktree (D3)."""

        def status(self, worktree):
            assert not (worktree / ARTIFACTS / "bmad-build-auto-result-1.md").exists()
            return super().status(worktree)

    case = _dev(
        tmp_path,
        evidence=("bmad-build-auto-result-1.md",),
        git=WatchingGit(refs={"HEAD": HEAD}, changed=(SPEC,), changes=[(".x", False, False)], files=_files()),
    )

    # Act
    case.target.execute(SESSION)

    # Assert
    [result] = case.results()
    assert result.fields["dirty"] is True


def test_should_write_nothing_on_a_repeat_read_when_the_attempt_already_has_a_result(tmp_path):
    # Arrange
    case = _dev(tmp_path)
    case.target.execute(SESSION)
    written = len(case.records.paths[RUN_LOG])

    # Act
    answer = case.target.execute(SESSION)

    # Assert
    assert (len(case.records.paths[RUN_LOG]), answer.to_data()) == (written, {})


def test_should_write_nothing_on_a_repeat_read_when_the_blocked_result_is_recorded(tmp_path):
    # Arrange
    case = _dev(tmp_path, status="in-progress")
    case.target.execute(SESSION)
    written = len(case.records.paths[RUN_LOG])
    rung = list(case.bus.commands)

    # Act
    case.target.execute(SESSION)

    # Assert
    assert (len(case.records.paths[RUN_LOG]), case.bus.commands) == (written, rung)


def test_should_write_two_results_when_two_attempts_read_the_same_head(tmp_path):
    # Arrange
    later = "7c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d"
    session = make_session(DEV_ID, Role.DEV, SESSION, 48211, story_id=STORY)
    case = _case(
        tmp_path,
        {RUN_LOG: [_move("claimed", sha=BASELINE), _move("building")]},
        sessions=[session],
    )

    # Act
    case.target.execute(SESSION)
    case.records.paths[RUN_LOG].extend(
        [_move("claimed", sha=later, lab_loop=1), _move("building", lab_loop=1)]
    )
    case.target.execute(SESSION)

    # Assert
    first, second = case.results()
    assert (first.fields["head"], second.fields["head"]) == (HEAD, HEAD)
    assert (first.fields["baseline_revision"], second.fields["baseline_revision"]) == (BASELINE, later)
    assert first.request_id != second.request_id


def test_should_answer_the_first_record_when_a_retry_writes_the_same_result(tmp_path):
    # Arrange
    session = make_session(DEV_ID, Role.DEV, SESSION, 48211, story_id=STORY)
    records = RetryRecords({RUN_LOG: [_move("claimed", sha=BASELINE), _move("building")]})
    bus = FakeBus()
    target = ReadBuildResultUseCase(
        records,
        FakeRegistry([session]),
        _read_git(),
        FakeLocks(),
        FakeProcess(),
        bus,
        FactoryHome(tmp_path / "home"),
        lambda: NOW,
    )
    _worktree(tmp_path)
    target.execute(SESSION)
    written, rung = len(records.paths[RUN_LOG]), list(bus.commands)
    # Act
    target.execute(SESSION)

    # Assert
    assert (len(records.paths[RUN_LOG]), bus.commands) == (written, rung)


def test_should_write_nothing_when_the_session_is_not_a_dev_agent(tmp_path):
    # Arrange
    validator = make_session("lab-1-validator", Role.VALIDATOR, SESSION, 48211, story_id=STORY)
    runs = {RUN_LOG: [_move("claimed", sha=BASELINE), _move("building")]}
    case = _case(tmp_path, runs, sessions=[validator])

    # Act
    answer = case.target.execute(SESSION)

    # Assert
    assert (len(case.records.paths[RUN_LOG]), answer.to_data()) == (2, {})


def test_should_write_nothing_when_the_dev_agents_story_is_not_building(tmp_path):
    # Arrange
    session = make_session(DEV_ID, Role.DEV, SESSION, 48211, story_id=STORY)
    runs = {RUN_LOG: [_move("claimed", sha=BASELINE)]}
    case = _case(tmp_path, runs, sessions=[session])

    # Act
    answer = case.target.execute(SESSION)

    # Assert
    assert (len(case.records.paths[RUN_LOG]), answer.to_data()) == (1, {})


def test_should_refuse_cf207_when_the_session_id_is_unknown(tmp_path):
    # Arrange
    case = _case(tmp_path, {RUN_LOG: [_move("claimed", sha=BASELINE), _move("building")]})

    # Act
    act = lambda: case.target.execute(SESSION)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY


def test_should_read_the_result_on_the_loop_when_a_building_story_has_no_dev_session(tmp_path):
    # Arrange
    runs = {RUN_LOG: [_move("claimed", sha=BASELINE), _move("building")]}
    case = _case(tmp_path, runs)

    # Act
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert result.fields["status"] == "in-review"


def test_should_write_nothing_on_the_loop_when_a_building_storys_dev_session_lives(tmp_path):
    # Arrange
    session = make_session(DEV_ID, Role.DEV, SESSION, 48211, story_id=STORY)
    runs = {RUN_LOG: [_move("claimed", sha=BASELINE), _move("building")]}
    case = _case(tmp_path, runs, sessions=[session], locks=FakeLocks(held={SESSION}))

    # Act
    case.target.execute_loop()

    # Assert
    assert case.results() == []


def test_should_write_nothing_on_the_loop_when_the_log_already_holds_a_result(tmp_path):
    # Arrange
    result = Record.create(
        "runner", RESULT, f"runner:build:{STORY}:{HEAD[:12]}", {"story_id": STORY, "head": HEAD}, NOW
    )
    runs = {RUN_LOG: [_move("claimed", sha=BASELINE), _move("building"), result]}
    case = _case(tmp_path, runs)

    # Act
    case.target.execute_loop()

    # Assert
    assert case.results() == [result]


def test_should_read_again_on_the_loop_when_the_worktree_head_moved_past_the_result(tmp_path):
    # Arrange
    older = Record.create(
        "runner", RESULT, f"runner:build:{STORY}:{BASELINE[:12]}", {"story_id": STORY, "head": BASELINE}, NOW
    )
    runs = {RUN_LOG: [_move("claimed", sha=BASELINE), _move("building"), older]}
    case = _case(tmp_path, runs)

    # Act
    case.target.execute_loop()

    # Assert
    assert [result.fields["head"] for result in case.results()] == [BASELINE, HEAD]


def test_should_write_a_blocked_result_when_the_worktree_holds_no_spec(tmp_path):
    # Arrange
    runs = {RUN_LOG: [_move("claimed", sha=BASELINE), _move("building")]}
    case = _case(tmp_path, runs, names=(), git=_read_git(files={}))

    # Act
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["spec_path"]) == (
        "blocked",
        f"{ARTIFACTS}/spec-{STORY}-*.md",
    )
    assert result.fields["reason"] == f"Story {STORY} has no spec at HEAD {HEAD[:12]}: the build wrote none"


def test_should_write_a_blocked_result_when_the_worktree_has_no_head(tmp_path):
    # Arrange
    runs = {RUN_LOG: [_move("claimed", sha=BASELINE), _move("building")]}
    case = _case(tmp_path, runs, git=_read_git(head=None, files={}))

    # Act
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["head"]) == ("blocked", "0" * 40)
    assert result.fields["reason"] == "the worktree has no HEAD: no commit to read"
    assert result.fields["dirty"] is True


def test_should_write_a_blocked_result_when_the_claim_recorded_no_sha(tmp_path):
    # Arrange
    runs = {RUN_LOG: [_move("claimed"), _move("building")]}
    case = _case(tmp_path, runs)

    # Act
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["baseline_revision"]) == ("blocked", "0" * 40)
    assert result.fields["reason"] == "the claim recorded no revision: no commit to compare"


def test_should_read_the_next_story_when_one_run_cannot_be_read(tmp_path):
    # Arrange
    class HalfBrokenGit(FakeGit):
        """`status` raises for one Story's worktree, as a locked index would."""

        def status(self, worktree):
            if f"story-{STORY}" in str(worktree):
                raise FactoryError(ErrorCode.UNKNOWN, "the index is locked")
            return super().status(worktree)

    other_spec = f"{ARTIFACTS}/spec-4-6-build.md"
    runs = {
        RUN_LOG: [_move("claimed", sha=BASELINE), _move("building")],
        f"runs/{OTHER}/state.jsonl": [
            _move("claimed", story_id=OTHER, sha=BASELINE),
            _move("building", story_id=OTHER),
        ],
    }
    case = _case(
        tmp_path,
        runs,
        git=HalfBrokenGit(refs={"HEAD": HEAD}, changed=(other_spec,), files=_files((other_spec,))),
    )
    _worktree(tmp_path, story_id=OTHER, names=(other_spec,))

    # Act
    case.target.execute_loop()

    # Assert
    assert case.results() == []
    assert [result.fields["story_id"] for result in case.results(f"runs/{OTHER}/state.jsonl")] == [OTHER]
