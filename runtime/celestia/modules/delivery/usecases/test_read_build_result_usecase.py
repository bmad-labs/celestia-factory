"""Story 4.5: `ReadBuildResultUseCase` reads one Story's build from files and reports it (AD-6).

The hook path (`hook.stop`) reads one Dev Agent session's Story, the loop path reads every `building` run,
live Dev included, and retries a lost stop, and run evidence leaves the worktree for
`.factory/runs/<story-id>/`. Story 9.3 adds the PR proof: an `in-review` result waits for the remote branch
and an open Story PR at `HEAD`, for the Dev session that owns the attempt.
"""

from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from types import SimpleNamespace

import pytest

from celestia.modules.control.usecases.fakes import FakeBus, FakeLocks
from celestia.modules.control.usecases.fakes import FakeSnapshots as NamedSnapshots
from celestia.modules.delivery.usecases.fakes import FakeRecords
from celestia.modules.delivery.usecases.read_build_result_usecase import ReadBuildResultUseCase
from celestia.modules.metering.commands.record_run_cost_command import RecordRunCostCommand
from celestia.modules.observing.usecases.fakes import FakeSnapshots
from celestia.modules.publishing.usecases.fakes import FakeAppToken, FakeGit
from celestia.modules.sessions.commands.stop_session_command import StopSessionCommand
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.modules.sessions.usecases.fakes import FakeProcess, FakeRegistry
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.build_result import IN_REVIEW, BuildOutcome
from celestia.shared.domain.types.awake_duration import AwakeDuration
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.github_objects import PullRequest, PullRequestState
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

STORY = "4-5"
OTHER = "4-6"
LAB = "lab-1"
DEV_ID = "lab-1-dev"
VALIDATOR_ID = "lab-1-validator"
SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
BASELINE = "0a1b2c3d4e5f60718293a4b5c6d7e8f901234567"
HEAD = "3f9a1c2b7d4e5f60718293a4b5c6d7e8f9012345"
# J1, from run `2026-12-08-01`: PR #137 opened at this head, and the result named no number.
RUN_PR = "31754492fb4f0e47e9d4caf351d63e4dd9a5c104"
RUN_PR_NUMBER = 137
FLIP = "8c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d"
NOW = datetime(2026, 11, 3, 8, 0, tzinfo=UTC)
BRANCH = f"story/{STORY}-build"
ARTIFACTS = ".ai-aftifacts/implementation-artifacts"
SPEC = f"{ARTIFACTS}/spec-4-5-build.md"
SECOND_SPEC = f"{ARTIFACTS}/spec-4-5-second.md"
RUN_LOG = f"runs/{STORY}/state.jsonl"
SETUP_STORY = "todo-cli.setup"
SETUP_BRANCH = "setup/add-the-toolchain"
SETUP_SPEC = ".ai-aftifacts/specs/spec-todo-cli/stories/setup-toolchain.md"
RUN_SETUP = f"runs/{SETUP_STORY}/state.jsonl"
PUSHES_LOG = "pushes.jsonl"
BRANCH_PUSHED = "branch.pushed"
# R21, from run `2026-12-06-03`: the claim at 03:26:28 named `9ce1277…`, the Dev pushed `2fde47a…` at
# 03:27:41 without a `building` move, and the run stayed `claimed` until the operator nudge.
CLAIM_SHA = "9ce1277a4b6c8d0e2f405162738495a6b7c8d9e0"
PUSHED = "2fde47a1b2c3d4e5f60718293a4b5c6d7e8f9012"
# A commit the Dev made and never pushed: the claimed read must take the pushed head, not `git` HEAD.
GIT_HEAD = "7e6d5c4b3a29182736455463728190a0b1c2d3e4"
SESSIONS_LOG = f"labs/{LAB}/agents/{DEV_ID}/sessions.jsonl"
DM_INBOX = "agents/delivery-manager/inbox.jsonl"
VALIDATOR_INBOX = f"labs/{LAB}/agents/{VALIDATOR_ID}/inbox.jsonl"
RESULT = "run.build-result"


class FakeBuildGitHub:
    """The PR the build-result read proves: `find_pr` by branch, `read_pr` by number."""

    def __init__(self, pull: int | None = 42, head: str = HEAD, state: str = "OPEN"):
        self.pull = pull
        self.head = head
        self.state = state
        self.failure: Exception | None = None
        self.looked_up: list[str] = []
        self.read: list[int] = []

    def find_pr(self, branch: str) -> PullRequest | None:
        self.looked_up.append(branch)
        if self.failure is not None:
            raise self.failure
        if self.pull is None:
            return None
        return PullRequest(self.pull, f"https://github.com/acme/shop/pull/{self.pull}")

    def read_pr(self, number: int) -> PullRequestState:
        self.read.append(number)
        return PullRequestState(
            number,
            "https://github.com/acme/shop/pull/42",
            self.head,
            BRANCH,
            "staging",
            self.state,
            None,
            "4-5: build",
        )


class FakeConfig:
    """`build_pr_wait_min`, the one setting the wait reads."""

    def __init__(self, wait_min: int = 15):
        self.wait_min = wait_min

    def load(self):
        return SimpleNamespace(
            factory=SimpleNamespace(timeouts=SimpleNamespace(build_pr_wait_min=self.wait_min))
        )


class FakeClock:
    """Wall time from the test's own `now`, with logged sleeps removed from every wait."""

    def __init__(self, now=None, sleeps=()):
        self._now = now or (lambda: NOW)
        self.sleeps = list(sleeps)

    def now(self):
        return self._now()

    def monotonic(self):
        return 0.0

    def awake_since(self, moment):
        return AwakeDuration.between(moment, self._now(), self.sleeps)


class ReadGit(FakeGit):
    """`FakeGit` whose Story worktree sits on `branch`."""

    def __init__(self, branch: str = BRANCH, **given):
        super().__init__(**given)
        self.branch = branch

    def current_branch(self, worktree):
        return self.branch


class CountingGit(ReadGit):
    """`ReadGit` that records every ref it reads, so a pass that reads no head is visible."""

    def __init__(self, branch: str = BRANCH, **given):
        super().__init__(branch, **given)
        self.refs_read: list[str] = []

    def ref_sha(self, worktree, ref):
        self.refs_read.append(ref)
        return super().ref_sha(worktree, ref)


class WindowRecords(FakeRecords):
    """`FakeRecords` that answers the run logs `log_paths` names and the records of one path."""

    def __init__(self, runs=None, pushes=()):
        super().__init__()
        self.runs = dict(runs or {})
        self.pushes = list(pushes)
        self.push_reads = 0
        self.paths.update({path: list(records) for path, records in self.runs.items()})

    def log_paths(self, pattern):
        return list(self.runs)

    def records(self, path):
        if path == PUSHES_LOG:
            self.push_reads += 1
            return list(self.pushes)
        return list(self.paths.get(path, ()))


class RetryRecords(WindowRecords):
    """A store with the real request-id contract that answers the log as the first read saw it."""

    def __init__(self, runs=None, pushes=()):
        super().__init__(runs, pushes)
        self.seen = {path: list(records) for path, records in self.runs.items()}
        self.appends = 0

    def records(self, path):
        if path == PUSHES_LOG:
            return list(self.pushes)
        return list(self.seen.get(path, ()))

    def append(self, path, record):
        self.appends += 1
        first = self._first.get((path, record.request_id))
        if first is not None:
            if first.same_content(record):
                return first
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


def _move(state, story_id=STORY, lab_id=LAB, sha=None, lab_loop=None, review_cycle=None, when=NOW):
    fields = {"story_id": story_id, "from": None, "to": state, "lab_id": lab_id}
    if sha is not None:
        fields["sha"] = sha
    if lab_loop is not None:
        fields["lab_loop"] = lab_loop
    if review_cycle is not None:
        fields["review_cycle"] = review_cycle
    return Record.create("delivery-manager", "run.state-changed", f"seed:{story_id}:{state}", fields, when)


def _push(sha, story_id=STORY, branch=BRANCH, when=NOW):
    """One `branch.pushed`: Story 9.20's record of a successful push, which names the head (R21)."""
    return Record.create(
        DEV_ID,
        BRANCH_PUSHED,
        f"push:{story_id}:{sha}",
        {"branch": branch, "sha": sha, "story_id": story_id},
        when,
    )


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


def _read_git(head=HEAD, changed=(SPEC,), files=None, remote=None, branch=BRANCH, **given):
    """The git a read sees: a worktree branch at `head`, whose specs the commit also holds."""
    if files is None:
        files = _files(head=head)
    pushed = head if remote is None else remote
    refs = {"HEAD": head}
    if branch is not None and pushed is not None:
        refs[f"origin/{branch}"] = pushed
    return ReadGit(branch=branch, refs=refs, changed=changed, files=files, **given)


def _case(
    tmp_path,
    runs,
    sessions=(),
    locks=None,
    process=None,
    git=None,
    github=None,
    config=None,
    app_token=None,
    now=None,
    clock=None,
    story_id=STORY,
    lab_id=LAB,
    status="in-review",
    names=(SPEC,),
    evidence=(),
    snapshots=None,
    records=None,
):
    records = records or WindowRecords(runs)
    bus = FakeBus()
    current = now or (lambda: NOW)
    target = ReadBuildResultUseCase(
        records,
        FakeRegistry(sessions),
        git or _read_git(files=_files(names, status)),
        github or FakeBuildGitHub(),
        app_token or FakeAppToken(),
        config or FakeConfig(),
        locks or FakeLocks(),
        process or FakeProcess(),
        bus,
        FactoryHome(tmp_path / "home"),
        clock or FakeClock(current),
        current,
        snapshots,
    )
    worktree = _worktree(tmp_path, story_id, lab_id, status, names, evidence)
    return Case(target, records, bus, worktree)


def _session_started(session_id=SESSION, story_id=STORY):
    """One Dev Agent launch record: `_attempt` reads this Story's newest one to name the attempt."""
    return Record.create(
        "runner",
        "session.started",
        f"runner:session:{session_id}:start",
        {"agent_id": DEV_ID, "session_id": session_id, "story_id": story_id},
        NOW,
    )


def _worktree_root(tmp_path, story_id=STORY, lab_id=LAB):
    """The worktree path `dispatch` records for a Story, as `_worktree` builds it."""
    return tmp_path / "home" / "work" / lab_id / f"story-{story_id}"


def _worktrees(tmp_path, story_id=STORY, lab_id=LAB, branch=BRANCH, kind="story"):
    """`worktrees.json` with this Story's one recorded worktree entry."""
    return FakeSnapshots(
        {
            "worktrees": [
                {
                    "path": str(_worktree_root(tmp_path, story_id, lab_id)),
                    "kind": kind,
                    "story_id": story_id,
                    "branch": branch,
                    "head": PUSHED,
                    "dirty": False,
                }
            ]
        }
    )


def _claim_id(case, path=RUN_LOG):
    """The newest claim move's record id: the attempt's half of the runner's keys."""
    claims = [
        record
        for record in case.records.paths[path]
        if record.kind == "run.state-changed" and record.fields.get("to") == "claimed"
    ]
    return claims[-1].id


def _dev(tmp_path, runs=None, **changes):
    """The hook path's usual state: a Dev Agent session over a `building` run and a flipped spec."""
    session = make_session(DEV_ID, Role.DEV, SESSION, 48211, story_id=STORY)
    runs = runs or {RUN_LOG: [_move("claimed", sha=BASELINE), _move("building")]}
    case = _case(tmp_path, runs, sessions=[session], **changes)
    case.records.paths[SESSIONS_LOG] = [_session_started()]
    return case


def _claimed(tmp_path, pushes=None, runs=None, git=None, github=None, snapshots=None, **changes):
    """R21's state: a re-dispatched `claimed` run, its live Dev, and the head that Dev pushed."""
    session = make_session(DEV_ID, Role.DEV, SESSION, 48211, story_id=STORY)
    runs = runs or {RUN_LOG: [_move("claimed", sha=CLAIM_SHA, when=NOW)]}
    case = _case(
        tmp_path,
        runs,
        sessions=[session],
        locks=FakeLocks(held={SESSION}),
        git=git or _read_git(head=PUSHED, branch=BRANCH),
        github=github or FakeBuildGitHub(head=PUSHED),
        snapshots=snapshots or _worktrees(tmp_path),
        **changes,
    )
    case.records.pushes = list(
        pushes if pushes is not None else [_push(PUSHED, when=NOW + timedelta(minutes=1))]
    )
    return case


RECOMMITTED = "5b2e7f9a0c1d3e4f60718293a4b5c6d7e8f90a1b"


def _commit_again(case):
    """The Dev of a re-dispatched Story pushes a commit of its own, with the PR moved to it."""
    git = case.target._git
    git.refs = {ref: RECOMMITTED for ref in git.refs}
    git.files = _files(head=RECOMMITTED)
    case.target._github = FakeBuildGitHub(head=RECOMMITTED)
    case.records.pushes.append(_push(RECOMMITTED, when=NOW + timedelta(minutes=30)))


def test_should_write_one_in_review_result_when_the_dev_agent_stops(tmp_path):
    # Arrange
    case = _dev(tmp_path)

    # Act
    answer = case.target.execute(SESSION)
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert result.request_id == f"runner:build:{STORY}:{HEAD[:12]}:{_claim_id(case)}"
    assert result.fields["status"] == "in-review"
    assert result.fields["spec_path"] == SPEC
    assert (result.fields["head"], result.fields["baseline_revision"]) == (HEAD, BASELINE)
    assert result.fields["dirty"] is False
    assert "reason" not in result.fields
    assert answer.to_data() == {}


def test_should_write_pr_137_when_the_build_result_for_31754492_is_in_review(tmp_path):
    # Arrange: J1's PR #137 opened at the pushed head, and the result must name its number.
    case = _dev(
        tmp_path,
        git=_read_git(head=RUN_PR),
        github=FakeBuildGitHub(pull=RUN_PR_NUMBER, head=RUN_PR),
    )

    # Act
    case.target.execute(SESSION)
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["head"]) == ("in-review", RUN_PR)
    assert result.fields["pr"] == RUN_PR_NUMBER


def test_should_write_no_pr_when_the_result_is_blocked(tmp_path):
    # Arrange: a blocked result names a reason, never a PR.
    case = _dev(tmp_path, status="blocked")

    # Act
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert "pr" not in result.fields


def test_should_keep_the_record_key_when_the_pr_is_added(tmp_path):
    # Arrange: the number follows the head and the claim; the key must not move.
    case = _dev(
        tmp_path,
        git=_read_git(head=RUN_PR),
        github=FakeBuildGitHub(pull=RUN_PR_NUMBER, head=RUN_PR),
    )

    # Act
    case.target.execute(SESSION)
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert result.request_id == f"runner:build:{STORY}:{RUN_PR[:12]}:{_claim_id(case)}"


def test_should_name_the_pr_in_the_dm_item_when_the_result_is_in_review(tmp_path):
    # Arrange
    case = _dev(
        tmp_path,
        git=_read_git(head=RUN_PR),
        github=FakeBuildGitHub(pull=RUN_PR_NUMBER, head=RUN_PR),
    )

    # Act
    case.target.execute(SESSION)
    case.target.execute_loop()

    # Assert
    [item] = case.records.paths[DM_INBOX]
    assert item.fields["summary"] == f"Story {STORY} build result: in-review at PR #{RUN_PR_NUMBER}"


def test_should_write_blocked_when_the_spec_reads_done_and_the_dev_is_gone(tmp_path):
    # Arrange: a run that really ended at `done`, whose Dev session no longer holds the lock.
    case = _dev(tmp_path, status="done")

    # Act
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert (result.fields["status"], "no flip to in-review" in result.fields["reason"]) == (
        "blocked",
        True,
    )


def test_should_write_one_in_review_result_when_done_is_followed_by_the_flip_commit(tmp_path):
    # Arrange: the override's first commit reads `done` while its Dev session is still live (R23).
    session = make_session(DEV_ID, Role.DEV, SESSION, 48211, story_id=STORY)
    git = _read_git(head=HEAD, files=_files(head=HEAD, status="done"))
    case = _case(
        tmp_path,
        {RUN_LOG: [_move("claimed", sha=BASELINE), _move("building")]},
        sessions=[session],
        locks=FakeLocks(held=(SESSION,)),
        git=git,
        github=FakeBuildGitHub(head=FLIP),
    )

    # Act: the hook reads the `done` commit, the flip lands, and the loop reads it.
    case.target.execute(SESSION)
    git.refs["HEAD"] = FLIP
    git.refs[f"origin/{BRANCH}"] = FLIP
    git.files.update(_files(head=FLIP, status="in-review"))
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["head"]) == ("in-review", FLIP)
    assert all("no flip to in-review" not in record.fields.get("reason", "") for record in case.results())


def test_should_read_the_setup_spec_from_the_worktree_when_the_flip_is_uncommitted(tmp_path):
    # Arrange: a setup Story branches from `main`, so its spec lives in the worktree, not in `HEAD`.
    worktree = _worktree(tmp_path, SETUP_STORY, status="in-review", names=(SETUP_SPEC,))
    snapshots = FakeSnapshots(
        {
            "worktrees": [
                {
                    "path": str(worktree),
                    "kind": "setup",
                    "story_id": SETUP_STORY,
                    "branch": SETUP_BRANCH,
                    "head": HEAD,
                    "dirty": True,
                }
            ]
        }
    )
    git = ReadGit(
        branch=SETUP_BRANCH,
        refs={"HEAD": HEAD, f"origin/{SETUP_BRANCH}": HEAD},
        changed=("pyproject.toml",),
        files={},
        changes=["?? .ai-aftifacts"],
    )
    session = make_session(DEV_ID, Role.DEV, SESSION, 48211, story_id=SETUP_STORY)
    case = _case(
        tmp_path,
        {
            RUN_SETUP: [
                _move("claimed", story_id=SETUP_STORY, sha=BASELINE),
                _move("building", story_id=SETUP_STORY),
            ]
        },
        sessions=[session],
        git=git,
        snapshots=snapshots,
        story_id=SETUP_STORY,
        names=(SETUP_SPEC,),
    )
    case.records.paths[SESSIONS_LOG] = [_session_started(story_id=SETUP_STORY)]

    # Act
    case.target.execute_loop()

    # Assert
    [result] = case.results(RUN_SETUP)
    assert result.fields["status"] == "in-review"
    assert result.fields["spec_path"] == SETUP_SPEC
    assert result.fields["head"] == HEAD
    assert result.fields["dirty"] is True
    # The flip stays uncommitted: neither the commit's tree nor its changed paths carry the spec.
    assert SETUP_SPEC not in git.files
    assert git.changed == ["pyproject.toml"]


@pytest.mark.parametrize("status", ["draft", "ready-for-dev", "in-progress"])
def test_should_write_nothing_when_the_turn_ends_with_the_spec_short_of_a_verdict(tmp_path, status):
    # Arrange
    case = _dev(tmp_path, status=status)

    # Act
    answer = case.target.execute(SESSION)

    # Assert
    assert (case.results(), case.bus.commands, answer.to_data()) == ([], [], {})
    assert case.records.paths.get(DM_INBOX, []) == []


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
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["spec_path"]) == ("in-review", SPEC)


def test_should_write_nothing_until_the_dev_session_ends_when_no_spec_is_committed(tmp_path):
    # Arrange
    case = _dev(tmp_path, names=(), git=_read_git(files={}), locks=FakeLocks(held={SESSION}))

    # Act
    case.target.execute(SESSION)
    case.target.execute_loop()
    while_live = (case.results(), list(case.bus.commands))
    case.target._locks = FakeLocks()
    case.target.execute_loop()

    # Assert
    assert while_live == ([], [])
    [result] = case.results()
    assert (result.fields["status"], "has no spec at HEAD" in result.fields["reason"]) == ("blocked", True)


def test_should_ignore_a_draft_spec_the_worktree_never_committed(tmp_path):
    # Arrange
    draft = f"{ARTIFACTS}/spec-4-5-draft.md"
    case = _dev(tmp_path, names=(SPEC, draft), git=_read_git(files=_files((SPEC,))))

    # Act
    case.target.execute(SESSION)
    case.target.execute_loop()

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
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert result.fields["status"] == "in-review"


def test_should_write_nothing_when_the_flip_is_not_committed_and_the_spec_is_still_in_progress(tmp_path):
    # Arrange
    case = _dev(
        tmp_path,
        git=_read_git(files=_files(status="in-progress"), changes=[(SPEC, False, False)]),
    )

    # Act
    answer = case.target.execute(SESSION)

    # Assert
    assert (case.results(), case.bus.commands, answer.to_data()) == ([], [], {})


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
    case = _dev(tmp_path, status="blocked")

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
    case = _dev(tmp_path, status="blocked")

    # Act
    case.target.execute(SESSION)

    # Assert
    [item] = case.records.paths[DM_INBOX]
    assert item.fields["summary"] == (
        f"Story {STORY} build result: blocked; status stayed blocked: no flip to in-review"
    )
    assert case.records.paths.get(VALIDATOR_INBOX, []) == []


def test_should_ring_the_dm_with_one_build_result_item_when_the_result_is_written(tmp_path):
    # Arrange
    case = _dev(tmp_path)

    # Act
    case.target.execute(SESSION)
    case.target.execute_loop()

    # Assert
    [item] = case.records.paths[DM_INBOX]
    assert (item.fields["to"], item.fields["item"]) == ("delivery-manager", "build-result")
    assert item.fields["summary"] == f"Story {STORY} build result: in-review at PR #42"
    assert item.fields["ref"] == case.results()[0].id


def test_should_wake_the_dm_and_end_the_dev_agent_when_the_result_is_written(tmp_path):
    # Arrange
    case = _dev(tmp_path)

    # Act
    case.target.execute(SESSION)
    case.target.execute_loop()

    # Assert
    assert case.bus.commands == [
        WakeAgentCommand("delivery-manager", "build-result"),
        WakeAgentCommand(VALIDATOR_ID, "build-result"),
        StopSessionCommand(DEV_ID, "story-end"),
    ]


def test_should_write_the_result_end_the_session_and_wake_the_dm_and_the_validator_when_the_branch_and_pr_hold_head(
    tmp_path,
):
    # Arrange
    case = _dev(tmp_path)

    # Act
    case.target.execute(SESSION)
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["head"]) == ("in-review", HEAD)
    [item] = case.records.paths[VALIDATOR_INBOX]
    assert (item.fields["to"], item.fields["item"], item.fields["ref"]) == (
        VALIDATOR_ID,
        "build-result",
        result.id,
    )
    assert result.fields["head"][:12] in item.fields["summary"]
    assert case.bus.commands == [
        WakeAgentCommand("delivery-manager", "build-result"),
        WakeAgentCommand(VALIDATOR_ID, "build-result"),
        StopSessionCommand(DEV_ID, "story-end"),
    ]


def test_should_write_no_result_and_keep_the_dev_session_when_the_spec_is_in_review_and_no_pr_holds_head(
    tmp_path,
):
    # Arrange
    case = _dev(tmp_path, github=FakeBuildGitHub(pull=None))

    # Act
    answer = case.target.execute(SESSION)
    case.target.execute_loop()

    # Assert
    assert (case.results(), case.bus.commands, answer.to_data()) == ([], [], {})
    assert case.records.paths.get(DM_INBOX, []) == []
    assert case.records.paths.get(VALIDATOR_INBOX, []) == []


def test_should_do_no_network_call_on_the_stop_hook_when_the_spec_is_in_review(tmp_path):
    # Arrange
    case = _dev(tmp_path)

    # Act
    case.target.execute(SESSION)

    # Assert
    assert case.results() == []
    assert [call[0] for call in case.target._git.calls if call[0] == "fetch"] == []
    assert case.target._github.looked_up == []
    assert case.target._github.read == []


def test_should_write_no_result_when_the_remote_branch_lags_head_even_with_an_open_pr(tmp_path):
    # Arrange
    case = _dev(tmp_path, git=_read_git(remote=BASELINE))

    # Act
    case.target.execute_loop()

    # Assert
    assert case.results() == []
    assert case.records.paths.get(DM_INBOX, []) == []


def test_should_write_no_result_when_the_worktree_is_on_another_story_branch(tmp_path):
    # Arrange
    case = _dev(tmp_path, git=_read_git(branch=f"story/{OTHER}-build"))

    # Act
    case.target.execute_loop()

    # Assert
    assert case.results() == []
    assert case.records.paths.get(DM_INBOX, []) == []
    assert case.bus.commands == []


def test_should_write_no_result_when_the_branch_holds_head_and_the_pr_names_another(tmp_path):
    # Arrange
    case = _dev(tmp_path, github=FakeBuildGitHub(head=BASELINE))

    # Act
    case.target.execute_loop()

    # Assert
    assert case.results() == []
    assert case.records.paths.get(DM_INBOX, []) == []


def test_should_write_no_result_when_the_pr_is_closed_at_head(tmp_path):
    # Arrange
    github = FakeBuildGitHub()
    case = _dev(tmp_path, github=github)

    # Act
    github.state = "CLOSED"
    case.target.execute_loop()

    # Assert
    assert case.results() == []


def test_should_write_a_blocked_result_naming_the_head_when_build_pr_wait_min_passes_with_no_pr(tmp_path):
    # Arrange
    clock = [NOW]
    case = _dev(tmp_path, github=FakeBuildGitHub(pull=None), now=lambda: clock[0])

    # Act
    case.target.execute_loop()
    clock[0] = NOW + timedelta(minutes=15)
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["reason"]) == (
        "blocked",
        f"no PR at {HEAD[:12]}",
    )
    assert case.bus.commands[-1] == StopSessionCommand(DEV_ID, "story-end")


def test_should_use_build_pr_wait_min_when_the_config_sets_two_minutes(tmp_path):
    # Arrange
    clock = [NOW]
    case = _dev(
        tmp_path,
        github=FakeBuildGitHub(pull=None),
        config=FakeConfig(wait_min=2),
        now=lambda: clock[0],
    )

    # Act
    case.target.execute_loop()
    clock[0] = NOW + timedelta(minutes=2)
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["reason"]) == ("blocked", f"no PR at {HEAD[:12]}")


def test_should_write_nothing_when_the_wait_has_not_passed_at_a_second_read(tmp_path):
    # Arrange
    clock = [NOW]
    case = _dev(tmp_path, github=FakeBuildGitHub(pull=None), now=lambda: clock[0])

    # Act
    case.target.execute_loop()
    clock[0] = NOW + timedelta(minutes=14)
    case.target.execute_loop()

    # Assert
    assert case.results() == []


def test_should_keep_waiting_when_a_logged_sleep_spans_the_wait_window(tmp_path):
    # Arrange
    wall = [NOW]
    clock = FakeClock(lambda: wall[0])
    case = _dev(tmp_path, github=FakeBuildGitHub(pull=None), now=lambda: wall[0], clock=clock)
    case.target.execute_loop()

    # Act
    clock.sleeps.append((NOW + timedelta(minutes=1), NOW + timedelta(minutes=30)))
    wall[0] = NOW + timedelta(minutes=30)
    case.target.execute_loop()

    # Assert
    assert case.results() == []


def test_should_write_the_blocked_result_when_the_awake_time_reaches_the_wait_window(tmp_path):
    # Arrange
    wall = [NOW]
    clock = FakeClock(lambda: wall[0])
    case = _dev(tmp_path, github=FakeBuildGitHub(pull=None), now=lambda: wall[0], clock=clock)
    case.target.execute_loop()

    # Act
    clock.sleeps.append((NOW, NOW + timedelta(minutes=5)))
    wall[0] = NOW + timedelta(minutes=20)
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["reason"]) == (
        "blocked",
        f"no PR at {HEAD[:12]}",
    )


def test_should_keep_waiting_and_write_nothing_when_the_pr_read_fails(tmp_path):
    # Arrange
    clock = [NOW]
    case = _dev(tmp_path, github=FakeBuildGitHub(pull=None), now=lambda: clock[0])

    # Act
    case.target.execute_loop()
    case.target._github.failure = FactoryError(ErrorCode.UNKNOWN, "gh did not answer")
    clock[0] = NOW + timedelta(minutes=16)
    case.target.execute_loop()

    # Assert
    assert case.results() == []
    assert case.records.paths.get(DM_INBOX, []) == []


def test_should_write_the_blocked_result_when_a_read_fault_spans_the_wait_and_a_clean_read_finds_no_pr(
    tmp_path,
):
    # Arrange
    clock = [NOW]
    github = FakeBuildGitHub(pull=None)
    case = _dev(tmp_path, github=github, now=lambda: clock[0])
    case.target.execute_loop()
    github.failure = FactoryError(ErrorCode.UNKNOWN, "gh did not answer")
    clock[0] = NOW + timedelta(minutes=16)
    case.target.execute_loop()

    # Act
    github.failure = None
    clock[0] = NOW + timedelta(minutes=20)
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["reason"]) == (
        "blocked",
        f"no PR at {HEAD[:12]}",
    )


def test_should_start_the_clock_at_a_faulting_first_read_and_block_at_a_clean_read_past_the_window(
    tmp_path,
):
    # Arrange
    clock = [NOW]
    github = FakeBuildGitHub(pull=None)
    github.failure = FactoryError(ErrorCode.UNKNOWN, "gh did not answer")
    case = _dev(tmp_path, github=github, now=lambda: clock[0])
    case.target.execute_loop()

    # Act
    github.failure = None
    clock[0] = NOW + timedelta(minutes=16)
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["reason"]) == (
        "blocked",
        f"no PR at {HEAD[:12]}",
    )


def test_should_write_the_result_when_a_read_fault_clears_and_the_pr_holds_head(tmp_path):
    # Arrange
    clock = [NOW]
    github = FakeBuildGitHub(pull=None)
    case = _dev(tmp_path, github=github, now=lambda: clock[0])
    github.failure = FactoryError(ErrorCode.UNKNOWN, "gh did not answer")
    case.target.execute_loop()

    # Act
    github.failure = None
    github.pull = 42
    clock[0] = NOW + timedelta(minutes=16)
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["head"]) == ("in-review", HEAD)


def test_should_restart_the_wait_when_the_spec_leaves_in_review_within_one_attempt(tmp_path):
    # Arrange
    clock = [NOW]
    case = _dev(tmp_path, github=FakeBuildGitHub(pull=None), now=lambda: clock[0])
    case.target.execute_loop()
    case.target._git.files[f"{HEAD}:{SPEC}"] = _spec_text("in-progress")
    clock[0] = NOW + timedelta(minutes=2)
    case.target.execute_loop()
    case.target._git.files[f"{HEAD}:{SPEC}"] = _spec_text("in-review")
    clock[0] = NOW + timedelta(minutes=16)

    # Act
    case.target.execute_loop()

    # Assert
    assert case.results() == []
    clock[0] = NOW + timedelta(minutes=32)
    case.target.execute_loop()
    [result] = case.results()
    assert result.fields["reason"] == f"no PR at {HEAD[:12]}"


def test_should_write_the_blocked_result_when_the_wait_runs_out_after_a_read_fault(tmp_path):
    # Arrange
    clock = [NOW]
    github = FakeBuildGitHub(pull=None)
    case = _dev(tmp_path, github=github, now=lambda: clock[0])
    case.target.execute_loop()
    github.failure = FactoryError(ErrorCode.UNKNOWN, "gh did not answer")
    clock[0] = NOW + timedelta(minutes=16)
    case.target.execute_loop()

    # Act
    github.failure = None
    clock[0] = NOW + timedelta(minutes=31)
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["reason"]) == (
        "blocked",
        f"no PR at {HEAD[:12]}",
    )


def test_should_wait_again_at_a_new_head_when_a_previous_head_waited(tmp_path):
    # Arrange
    clock = [NOW]
    later = "7c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d"
    session = make_session(DEV_ID, Role.DEV, SESSION, 48211, story_id=STORY)
    case = _case(
        tmp_path,
        {RUN_LOG: [_move("claimed", sha=BASELINE), _move("building")]},
        sessions=[session],
        github=FakeBuildGitHub(pull=None),
        now=lambda: clock[0],
    )
    case.target.execute_loop()
    case.records.paths[RUN_LOG].extend(
        [_move("claimed", sha=later, lab_loop=1), _move("building", lab_loop=1)]
    )
    case.target._git.refs["HEAD"] = later
    case.target._git.refs[f"origin/{BRANCH}"] = later
    case.target._git.files[f"{later}:{SPEC}"] = _spec_text("in-review")

    # Act
    clock[0] = NOW + timedelta(minutes=16)
    case.target.execute_loop()

    # Assert
    assert case.results() == []


def test_should_wait_again_when_a_new_attempt_starts_at_the_same_head(tmp_path):
    # Arrange
    clock = [NOW]
    session = make_session(DEV_ID, Role.DEV, SESSION, 48211, story_id=STORY)
    case = _case(
        tmp_path,
        {RUN_LOG: [_move("claimed", sha=BASELINE), _move("building")]},
        sessions=[session],
        github=FakeBuildGitHub(pull=None),
        now=lambda: clock[0],
    )
    case.target.execute_loop()
    case.records.paths[RUN_LOG].extend(
        [_move("claimed", sha=BASELINE, lab_loop=1), _move("building", lab_loop=1)]
    )

    # Act
    clock[0] = NOW + timedelta(minutes=16)
    case.target.execute_loop()

    # Assert
    assert case.results() == []
    clock[0] = NOW + timedelta(minutes=31)
    case.target.execute_loop()
    [result] = case.results()
    assert result.fields["reason"] == f"no PR at {HEAD[:12]}"


def test_should_wait_its_own_window_when_a_new_session_takes_over_at_the_same_head(tmp_path):
    # Arrange
    clock = [NOW]
    other = "8e2f3a4b5c6d7e8f90a1b2c3d4e5f60718293a4b"
    case = _dev(tmp_path, github=FakeBuildGitHub(pull=None), now=lambda: clock[0])
    case.target.execute_loop()
    case.records.paths[SESSIONS_LOG].append(_session_started(other))
    clock[0] = NOW + timedelta(minutes=16)

    # Act
    case.target.execute_loop()

    # Assert
    assert case.results() == []
    clock[0] = NOW + timedelta(minutes=31)
    case.target.execute_loop()
    [result] = case.results()
    assert result.fields["reason"] == f"no PR at {HEAD[:12]}"


def test_should_key_the_wait_to_its_own_story_when_the_lab_log_holds_two_stories(tmp_path):
    # Arrange
    clock = [NOW]
    other = "8e2f3a4b5c6d7e8f90a1b2c3d4e5f60718293a4b"
    case = _dev(tmp_path, github=FakeBuildGitHub(pull=None), now=lambda: clock[0])
    case.target.execute_loop()
    case.records.paths[SESSIONS_LOG].append(_session_started(other, story_id=OTHER))
    clock[0] = NOW + timedelta(minutes=16)

    # Act
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["reason"]) == (
        "blocked",
        f"no PR at {HEAD[:12]}",
    )


def test_should_drop_the_old_attempt_when_a_newer_session_starts(tmp_path):
    # Arrange
    clock = [NOW]
    other = "8e2f3a4b5c6d7e8f90a1b2c3d4e5f60718293a4b"
    case = _dev(tmp_path, github=FakeBuildGitHub(pull=None), now=lambda: clock[0])
    case.target.execute_loop()
    case.records.paths[SESSIONS_LOG].append(_session_started(other))
    clock[0] = NOW + timedelta(minutes=1)

    # Act
    case.target.execute_loop()

    # Assert
    assert (STORY, SESSION) not in case.target._first_seen
    assert (STORY, other) in case.target._first_seen


def test_should_drop_the_storys_wait_and_evidence_when_its_run_leaves_building(tmp_path):
    # Arrange
    case = _dev(
        tmp_path,
        github=FakeBuildGitHub(pull=None),
        evidence=("bmad-build-auto-result-1.md",),
    )
    case.target.execute_loop()
    case.records.paths[RUN_LOG].append(_move("validating"))

    # Act
    case.target.execute_loop()

    # Assert
    assert [key for key in case.target._first_seen if key[0] == STORY] == []
    assert [key for key in case.target._evidence if key[0] == STORY] == []


def test_should_not_carry_evidence_from_a_dead_session_into_the_next_attempt(tmp_path):
    # Arrange
    other = "8e2f3a4b5c6d7e8f90a1b2c3d4e5f60718293a4b"
    case = _dev(
        tmp_path,
        evidence=("bmad-build-auto-result-1.md",),
        git=_read_git(files=_files(status="in-progress")),
    )
    case.target.execute(SESSION)
    case.records.paths[SESSIONS_LOG].append(_session_started(other))
    case.target._git.files[f"{HEAD}:{SPEC}"] = _spec_text("in-review")

    # Act
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert "evidence" not in result.fields


def test_should_ring_the_dm_and_the_validator_once_when_the_pr_appears_for_a_recorded_in_review_head(
    tmp_path,
):
    # Arrange
    result = Record.create(
        "runner",
        RESULT,
        f"runner:build:{STORY}:{HEAD[:12]}:0",
        {"story_id": STORY, "status": "in-review", "head": HEAD},
        NOW,
    )
    github = FakeBuildGitHub(pull=None)
    case = _case(
        tmp_path,
        {RUN_LOG: [_move("claimed", sha=BASELINE), _move("building"), result]},
        github=github,
    )

    # Act
    case.target.execute_loop()
    github.pull = 42
    case.target.execute_loop()
    case.target.execute_loop()

    # Assert
    assert [item.fields["ref"] for item in case.records.paths[DM_INBOX]] == [result.id]
    assert [item.fields["ref"] for item in case.records.paths[VALIDATOR_INBOX]] == [result.id]
    assert case.bus.commands == [
        WakeAgentCommand("delivery-manager", "build-result"),
        WakeAgentCommand(VALIDATOR_ID, "build-result"),
    ]


def test_should_name_the_proved_pr_when_a_record_written_before_the_field_is_rung_late(tmp_path):
    # Arrange: a record from before 9.22 holds no `pr`; the late ring still knows the number it proved.
    result = Record.create(
        "runner",
        RESULT,
        f"runner:build:{STORY}:{HEAD[:12]}:0",
        {"story_id": STORY, "status": "in-review", "head": HEAD},
        NOW,
    )
    github = FakeBuildGitHub(pull=None)
    case = _case(
        tmp_path,
        {RUN_LOG: [_move("claimed", sha=BASELINE), _move("building"), result]},
        github=github,
    )

    # Act
    case.target.execute_loop()
    github.pull = 42
    case.target.execute_loop()

    # Assert
    [item] = case.records.paths[DM_INBOX]
    assert item.fields["summary"] == f"Story {STORY} build result: in-review at PR #42"


def test_should_leave_the_pr_out_when_the_record_holds_a_bool(tmp_path):
    # Arrange: `True` is an `int` in Python; a bool is not a PR number and must not print as `#True`.
    result = Record.create(
        "runner",
        RESULT,
        f"runner:build:{STORY}:{HEAD[:12]}:0",
        {"story_id": STORY, "status": "in-review", "head": HEAD, "pr": True},
        NOW,
    )
    case = _case(tmp_path, {RUN_LOG: []})

    # Act
    case.target._ring(STORY, LAB, result, BuildOutcome(IN_REVIEW))

    # Assert
    [item] = case.records.paths[DM_INBOX]
    assert item.fields["summary"] == f"Story {STORY} build result: in-review"


def test_should_not_ring_the_validator_when_the_recorded_head_is_blocked(tmp_path):
    # Arrange
    result = Record.create(
        "runner",
        RESULT,
        f"runner:build:{STORY}:{HEAD[:12]}:0",
        {"story_id": STORY, "status": "blocked", "head": HEAD, "reason": "the build wrote none"},
        NOW,
    )
    case = _case(tmp_path, {RUN_LOG: [_move("claimed", sha=BASELINE), _move("building"), result]})

    # Act
    case.target.execute_loop()

    # Assert
    assert case.records.paths.get(VALIDATOR_INBOX, []) == []


def test_should_move_the_run_evidence_out_of_the_worktree_when_the_result_is_read(tmp_path):
    # Arrange
    case = _dev(tmp_path, evidence=("bmad-build-auto-result-1.md", "intent-gap.patch"))

    # Act
    case.target.execute(SESSION)
    case.target.execute_loop()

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
    class WatchingGit(ReadGit):
        """`status` fails while the run's own result file still sits in the worktree (D3)."""

        def status(self, worktree):
            assert not (worktree / ARTIFACTS / "bmad-build-auto-result-1.md").exists()
            return super().status(worktree)

    case = _dev(
        tmp_path,
        evidence=("bmad-build-auto-result-1.md",),
        git=WatchingGit(
            refs={"HEAD": HEAD, f"origin/{BRANCH}": HEAD},
            changed=(SPEC,),
            changes=[(".x", False, False)],
            files=_files(),
        ),
    )

    # Act
    case.target.execute(SESSION)
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert result.fields["dirty"] is True


def test_should_carry_evidence_moved_at_an_earlier_head_when_the_result_lands_at_a_later_head(tmp_path):
    # Arrange
    later = "7c1d2e3f4a5b6c7d8e9f0a1b2c3d4e5f6a7b8c9d"
    case = _dev(
        tmp_path,
        evidence=("bmad-build-auto-result-1.md",),
        git=_read_git(files=_files(status="in-progress")),
        github=FakeBuildGitHub(head=later),
    )
    case.target.execute(SESSION)
    case.target._git.refs["HEAD"] = later
    case.target._git.refs[f"origin/{BRANCH}"] = later
    case.target._git.files[f"{later}:{SPEC}"] = _spec_text("in-review")

    # Act
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert (result.fields["head"], result.fields["evidence"]) == (
        later,
        [f"runs/{STORY}/bmad-build-auto-result-1.md"],
    )


def test_should_write_nothing_on_a_repeat_read_when_the_attempt_already_has_a_result(tmp_path):
    # Arrange
    case = _dev(tmp_path)
    case.target.execute_loop()
    written = len(case.records.paths[RUN_LOG])
    rung = len(case.bus.commands)

    # Act
    answer = case.target.execute(SESSION)
    case.target.execute_loop()

    # Assert
    assert (len(case.records.paths[RUN_LOG]), len(case.bus.commands), answer.to_data()) == (
        written,
        rung,
        {},
    )


def test_should_write_nothing_on_a_repeat_read_when_the_blocked_result_is_recorded(tmp_path):
    # Arrange
    case = _dev(tmp_path, status="blocked")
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
    case.target.execute_loop()
    case.records.paths[RUN_LOG].extend(
        [_move("claimed", sha=later, lab_loop=1), _move("building", lab_loop=1)]
    )
    case.target.execute(SESSION)
    case.target.execute_loop()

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
        FakeBuildGitHub(),
        FakeAppToken(),
        FakeConfig(),
        FakeLocks(),
        FakeProcess(),
        bus,
        FactoryHome(tmp_path / "home"),
        FakeClock(),
        lambda: NOW,
    )
    _worktree(tmp_path)
    target.execute_loop()
    written, rung = len(records.paths[RUN_LOG]), list(bus.commands)
    # Act
    target.execute_loop()

    # Assert
    assert (len(records.paths[RUN_LOG]), bus.commands) == (written, rung)


def test_should_write_an_in_review_result_when_a_claimed_run_with_a_live_dev_pushed_2fde47a(tmp_path):
    # Arrange: the run stalled for 24 minutes because no `building` move reached the log (R21).
    case = _claimed(tmp_path)

    # Act
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["head"]) == ("in-review", PUSHED)
    assert result.fields["baseline_revision"] == CLAIM_SHA
    assert len(case.records.paths[DM_INBOX]) == 1


def test_should_ring_the_dm_when_a_claimed_runs_head_is_read(tmp_path):
    # Arrange
    case = _claimed(tmp_path)

    # Act
    case.target.execute_loop()

    # Assert
    [item] = case.records.paths[DM_INBOX]
    assert (item.fields["to"], item.fields["item"]) == ("delivery-manager", "build-result")
    assert any(
        WakeAgentCommand("delivery-manager", "build-result") == command for command in case.bus.commands
    )


def test_should_write_a_blocked_result_on_the_stop_hook_when_a_claimed_runs_dev_pushed(tmp_path):
    # Arrange: the Stop hook reads the same pushed head, but it never proves a PR.
    case = _claimed(
        tmp_path,
        git=_read_git(head=PUSHED, branch=BRANCH, files=_files(status="blocked", head=PUSHED)),
        status="blocked",
    )

    # Act
    case.target.execute(SESSION)

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["head"]) == ("blocked", PUSHED)


def test_should_write_nothing_when_a_claimed_run_has_no_live_dev(tmp_path):
    # Arrange: the Dev session is gone, so `ReconcileRunsUseCase` re-dispatches the run instead.
    session = make_session(DEV_ID, Role.DEV, SESSION, 48211, story_id=STORY)
    runs = {RUN_LOG: [_move("claimed", sha=CLAIM_SHA, when=NOW)]}
    case = _case(tmp_path, runs, sessions=[session], git=_read_git(head=PUSHED))
    case.records.pushes = [_push(PUSHED, when=NOW + timedelta(minutes=1))]

    # Act
    case.target.execute_loop()

    # Assert
    assert (case.results(), case.records.paths.get(DM_INBOX, [])) == ([], [])


def test_should_write_nothing_when_the_claimed_head_already_has_a_result(tmp_path):
    # Arrange: the move append failed after the result, so the run stayed `claimed` at the read head.
    result = Record.create(
        "runner",
        RESULT,
        f"runner:build:{STORY}:{PUSHED[:12]}:0",
        {"story_id": STORY, "status": "in-review", "head": PUSHED},
        NOW + timedelta(minutes=2),
    )
    runs = {RUN_LOG: [_move("claimed", sha=CLAIM_SHA, when=NOW), result]}
    case = _claimed(tmp_path, runs=runs)

    # Act
    case.target.execute_loop()

    # Assert
    assert case.results() == [result]


def test_should_read_the_baseline_of_the_newest_claim_when_the_story_was_redispatched(tmp_path):
    # Arrange: the first attempt started at `0496f85…`; the send-back claimed again at `9ce1277…`.
    first = "0496f85a1b2c3d4e5f60718293a4b5c6d7e8f901"
    runs = {
        RUN_LOG: [
            _move("claimed", sha=first, when=NOW),
            _move("building", when=NOW + timedelta(minutes=1)),
            _move("claimed", sha=CLAIM_SHA, when=NOW + timedelta(minutes=2)),
        ]
    }
    case = _claimed(tmp_path, runs=runs, pushes=[_push(PUSHED, when=NOW + timedelta(minutes=3))])

    # Act
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert result.fields["baseline_revision"] == CLAIM_SHA


def test_should_write_nothing_when_the_newest_push_is_not_after_the_claim(tmp_path):
    # Arrange: at 03:26:28 the newest push was still the attempt's before it, `3f5ea07…`.
    case = _claimed(tmp_path, pushes=[_push(PUSHED, when=NOW - timedelta(minutes=1))])

    # Act
    case.target.execute_loop()

    # Assert
    assert (case.results(), case.records.paths.get(DM_INBOX, [])) == ([], [])


def _pushed_move(case):
    return [
        record
        for record in case.records.paths[RUN_LOG]
        if record.kind == "run.state-changed" and record.request_id.startswith("runner:building:")
    ]


def test_should_write_the_building_move_keyed_on_the_head_when_a_live_dev_pushed_from_claimed(tmp_path):
    # Arrange
    case = _claimed(tmp_path)

    # Act
    case.target.execute_loop()

    # Assert
    [move] = _pushed_move(case)
    [result] = case.results()
    assert move.request_id == f"runner:building:{STORY}:{PUSHED}:{_claim_id(case)}"
    assert (move.agent, move.fields["from"], move.fields["to"]) == ("runner", "claimed", "building")
    assert (move.fields["sha"], move.fields["lab_id"]) == (PUSHED, LAB)
    assert case.records.paths[RUN_LOG].index(move) < case.records.paths[RUN_LOG].index(result)


def test_should_write_one_building_move_when_the_loop_runs_again(tmp_path):
    # Arrange
    case = _claimed(tmp_path)

    # Act
    case.target.execute_loop()
    case.target.execute_loop()

    # Assert
    assert (len(_pushed_move(case)), len(case.results())) == (1, 1)


def test_should_not_write_a_building_move_when_the_run_is_already_building(tmp_path):
    # Arrange
    runs = {RUN_LOG: [_move("claimed", sha=CLAIM_SHA), _move("building")]}
    case = _dev(tmp_path, runs=runs)

    # Act
    case.target.execute_loop()

    # Assert
    assert _pushed_move(case) == []


def test_should_keep_the_read_when_the_building_move_cannot_write(tmp_path):
    # Arrange: a missing move must not hide a result.
    case = _claimed(tmp_path)
    case.records.failures[RUN_LOG] = [FactoryError(ErrorCode.RECORD_UNKNOWN, "the log is full")]

    # Act
    case.target.execute_loop()

    # Assert
    assert (_pushed_move(case), [result.fields["head"] for result in case.results()]) == ([], [PUSHED])


def test_should_skip_a_push_of_another_branch_when_the_claimed_head_is_read(tmp_path):
    # Arrange: the Dev pushed a side branch that carries the Story id; only the Story's branch counts.
    case = _claimed(
        tmp_path,
        pushes=[_push(PUSHED, branch=f"story/{STORY}-alt", when=NOW + timedelta(minutes=1))],
    )

    # Act
    case.target.execute_loop()

    # Assert
    assert (_pushed_move(case), case.results()) == ([], [])


def test_should_read_the_recorded_setup_branch_when_a_claimed_setup_run_pushed(tmp_path):
    # Arrange: a setup Story owns only the `setup/<slug>` branch its worktrees record (R1-15-2).
    worktree = _worktree(tmp_path, SETUP_STORY, status="in-review", names=(SETUP_SPEC,))
    snapshots = FakeSnapshots(
        {
            "worktrees": [
                {
                    "path": str(worktree),
                    "kind": "setup",
                    "story_id": SETUP_STORY,
                    "branch": SETUP_BRANCH,
                    "head": PUSHED,
                    "dirty": True,
                }
            ]
        }
    )
    git = ReadGit(
        branch=SETUP_BRANCH,
        refs={"HEAD": PUSHED, f"origin/{SETUP_BRANCH}": PUSHED},
        changed=("pyproject.toml",),
        files={},
        changes=["?? .ai-aftifacts"],
    )
    session = make_session(DEV_ID, Role.DEV, SESSION, 48211, story_id=SETUP_STORY)
    case = _case(
        tmp_path,
        {RUN_SETUP: [_move("claimed", story_id=SETUP_STORY, sha=CLAIM_SHA, when=NOW)]},
        sessions=[session],
        locks=FakeLocks(held={SESSION}),
        git=git,
        github=FakeBuildGitHub(head=PUSHED),
        snapshots=snapshots,
        story_id=SETUP_STORY,
        names=(SETUP_SPEC,),
    )
    case.records.pushes = [
        _push(PUSHED, story_id=SETUP_STORY, branch=SETUP_BRANCH, when=NOW + timedelta(minutes=1))
    ]

    # Act
    case.target.execute_loop()

    # Assert
    [result] = case.results(RUN_SETUP)
    assert result.fields["head"] == PUSHED


def test_should_prove_the_recorded_branch_when_the_worktree_sits_on_a_side_branch(tmp_path):
    # Arrange: the Dev pushed the Story branch and then checked out a side branch (R3).
    alt = f"story/{STORY}-alt"
    git = ReadGit(
        branch=alt,
        refs={"HEAD": PUSHED, f"origin/{BRANCH}": PUSHED, f"origin/{alt}": "0" * 40},
        changed=(SPEC,),
        files=_files(head=PUSHED),
    )
    github = FakeBuildGitHub(head=PUSHED)
    case = _claimed(tmp_path, git=git, github=github)

    # Act
    case.target.execute_loop()

    # Assert: the proof asks for the Story PR, not the side branch, so the result is `in-review`.
    [result] = case.results()
    assert (result.fields["status"], result.fields["head"]) == ("in-review", PUSHED)
    assert github.looked_up == [BRANCH]


def test_should_warn_and_read_the_live_branch_when_the_worktrees_record_has_no_entry(tmp_path, caplog):
    # Arrange: the record lost the Story's entry; the read must not stall in silence (R3).
    case = _claimed(tmp_path, snapshots=FakeSnapshots({}))

    # Act
    with caplog.at_level("WARNING"):
        case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert result.fields["head"] == PUSHED
    assert any("names no branch" in record.message for record in caplog.records)


def test_should_read_the_pushed_head_when_the_worktree_head_is_ahead_of_it(tmp_path):
    # Arrange: an unpushed commit is not a head a PR can carry; the push record names the read (R1-15-10).
    case = _claimed(
        tmp_path,
        git=_read_git(head=GIT_HEAD, branch=BRANCH, remote=PUSHED, files=_files(head=PUSHED)),
    )

    # Act
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert result.fields["head"] == PUSHED


def test_should_ignore_a_live_dev_entry_that_names_no_story(tmp_path, caplog):
    # Arrange: the Lab's Dev entry names no Story, so it is not this Story's Dev (R1-15-3).
    session = make_session(DEV_ID, Role.DEV, SESSION, 48211)
    result = Record.create(
        "runner",
        RESULT,
        f"runner:build:{STORY}:{PUSHED[:12]}:0:0",
        {"story_id": STORY, "status": "in-review", "head": PUSHED},
        NOW + timedelta(minutes=2),
    )
    runs = {RUN_LOG: [_move("claimed", sha=CLAIM_SHA, when=NOW), result]}
    case = _case(
        tmp_path,
        runs,
        sessions=[session],
        locks=FakeLocks(held={SESSION}),
        git=_read_git(head=GIT_HEAD, branch=BRANCH, remote=PUSHED, files=_files(head=PUSHED)),
    )
    case.records.pushes = [_push(PUSHED, when=NOW + timedelta(minutes=1))]

    # Act
    with caplog.at_level("WARNING"):
        case.target.execute_loop()
        case.target.execute_loop()

    # Assert: no stop on that session, and one line explains the wait (R2-15-5).
    assert case.bus.commands == []
    assert len([record for record in caplog.records if "names no Story" in record.message]) == 1


def test_should_write_a_new_result_only_for_a_new_commit_when_a_review_sends_the_story_back(tmp_path):
    # Arrange: the push after the send-back names the head already read (R1-15-1).
    first = "0496f85a1b2c3d4e5f60718293a4b5c6d7e8f901"
    earlier = Record.create(
        "runner",
        RESULT,
        f"runner:build:{STORY}:{PUSHED[:12]}:0",
        {"story_id": STORY, "status": "in-review", "head": PUSHED, "baseline_revision": first},
        NOW,
    )
    runs = {
        RUN_LOG: [
            _move("claimed", sha=first, when=NOW),
            _move("building", when=NOW + timedelta(minutes=1)),
            earlier,
            _move("reviewing", when=NOW + timedelta(minutes=2)),
            _move("claimed", sha=CLAIM_SHA, review_cycle=1, when=NOW + timedelta(minutes=3)),
        ]
    }
    case = _claimed(tmp_path, runs=runs, pushes=[_push(PUSHED, when=NOW + timedelta(minutes=4))])

    # Act
    case.target.execute_loop()
    at_the_old_commit = case.results()
    _commit_again(case)
    case.target.execute_loop()

    # Assert
    assert at_the_old_commit == [earlier]
    [move] = _pushed_move(case)
    results = case.results()
    assert move.request_id == f"runner:building:{STORY}:{PUSHED}:{_claim_id(case)}"
    assert [result.fields["baseline_revision"] for result in results] == [first, CLAIM_SHA]
    assert len(case.records.paths[DM_INBOX]) == 1


def test_should_take_a_cost_reading_after_the_building_move(tmp_path):
    # Arrange: AD-13 gives every run state a reading, the runner's own move included (R1-15-6).
    case = _claimed(tmp_path)

    # Act
    case.target.execute_loop()

    # Assert
    [cost] = [command for command in case.bus.commands if isinstance(command, RecordRunCostCommand)]
    assert (cost.story_id, cost.state, cost.request_id) == (
        STORY,
        "building",
        f"runner:building:{STORY}:{PUSHED}:{_claim_id(case)}",
    )


def test_should_answer_one_move_and_one_result_when_the_store_replays_the_same_ids(tmp_path):
    # Arrange: the store answers a repeated id with the first record when its content matches.
    records = RetryRecords({RUN_LOG: [_move("claimed", sha=CLAIM_SHA, when=NOW)]})
    records.pushes = [_push(PUSHED, when=NOW + timedelta(minutes=1))]
    case = _case(
        tmp_path,
        {RUN_LOG: [_move("claimed", sha=CLAIM_SHA, when=NOW)]},
        sessions=[make_session(DEV_ID, Role.DEV, SESSION, 48211, story_id=STORY)],
        locks=FakeLocks(held={SESSION}),
        git=_read_git(head=GIT_HEAD, branch=BRANCH, remote=PUSHED, files=_files(head=PUSHED)),
        github=FakeBuildGitHub(head=PUSHED),
        snapshots=_worktrees(tmp_path),
        records=records,
    )

    # Act
    case.target.execute_loop()
    case.target.execute_loop()

    # Assert: the second pass re-attempted the move and the result, and the store kept the first of each
    # (four appends on the first pass, two on the replay).
    assert (len(_pushed_move(case)), len(case.results())) == (1, 1)
    assert records.appends == 6


def test_should_keep_the_read_when_the_cost_reading_fails(tmp_path):
    # Arrange: the handler that takes the reading is not registered; the move and the read stand.
    case = _claimed(tmp_path)
    case.bus.failures = [LookupError("no handler")]

    # Act
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert result.fields["head"] == PUSHED


def test_should_read_nothing_when_the_worktree_branch_is_another_storys(tmp_path):
    # Arrange: the recorded branch names Story 4-6, so it is not this Story's own branch (R2-15-4).
    other_branch = f"story/{OTHER}-build"
    case = _claimed(
        tmp_path,
        snapshots=_worktrees(tmp_path, branch=other_branch),
        pushes=[_push(PUSHED, branch=other_branch, when=NOW + timedelta(minutes=1))],
    )

    # Act
    case.target.execute_loop()

    # Assert
    assert (_pushed_move(case), case.results()) == ([], [])


def test_should_keep_the_recorded_branch_when_the_worktree_moved_to_a_side_branch(tmp_path, caplog):
    # Arrange: the Dev switched the worktree to `story/4-5-alt` and pushed it; the record still says the
    # Story's branch, so the alt push is not the Story's head (R2-15-1, R2-15-7).
    alt = f"story/{STORY}-alt"
    case = _claimed(
        tmp_path,
        git=_read_git(head=PUSHED, branch=alt),
        pushes=[_push(PUSHED, branch=alt, when=NOW + timedelta(minutes=1))],
    )

    # Act
    with caplog.at_level("WARNING"):
        case.target.execute_loop()

    # Assert
    assert (_pushed_move(case), case.results()) == ([], [])
    assert any("is not the Story's branch" in record.message for record in caplog.records)


def test_should_write_a_new_result_only_for_a_new_commit_when_a_parked_run_is_claimed_again(tmp_path):
    # Arrange: `parked → claimed` raises neither counter, so only the claim id separates the attempts.
    first = "0496f85a1b2c3d4e5f60718293a4b5c6d7e8f901"
    earlier = Record.create(
        "runner",
        RESULT,
        f"runner:build:{STORY}:{PUSHED[:12]}:0:0",
        {"story_id": STORY, "status": "in-review", "head": PUSHED, "baseline_revision": first},
        NOW,
    )
    runs = {
        RUN_LOG: [
            _move("claimed", sha=first, when=NOW),
            _move("building", when=NOW + timedelta(minutes=1)),
            earlier,
            _move("parked", when=NOW + timedelta(minutes=2)),
            _move("claimed", sha=CLAIM_SHA, when=NOW + timedelta(minutes=3)),
        ]
    }
    case = _claimed(tmp_path, runs=runs, pushes=[_push(PUSHED, when=NOW + timedelta(minutes=4))])

    # Act
    case.target.execute_loop()
    at_the_old_commit = case.results()
    _commit_again(case)
    case.target.execute_loop()

    # Assert
    assert at_the_old_commit == [earlier]
    [move] = _pushed_move(case)
    results = case.results()
    assert move.request_id == f"runner:building:{STORY}:{PUSHED}:{_claim_id(case)}"
    assert [result.fields["baseline_revision"] for result in results] == [first, CLAIM_SHA]
    assert len(case.records.paths[DM_INBOX]) == 1


def test_should_write_a_new_result_only_for_a_new_commit_when_a_merging_run_is_claimed_again(tmp_path):
    # Arrange: `merging → claimed` raises neither counter either (R2-15-2).
    first = "0496f85a1b2c3d4e5f60718293a4b5c6d7e8f901"
    earlier = Record.create(
        "runner",
        RESULT,
        f"runner:build:{STORY}:{PUSHED[:12]}:0:0",
        {"story_id": STORY, "status": "in-review", "head": PUSHED, "baseline_revision": first},
        NOW,
    )
    runs = {
        RUN_LOG: [
            _move("claimed", sha=first, when=NOW),
            _move("building", when=NOW + timedelta(minutes=1)),
            earlier,
            _move("validating", when=NOW + timedelta(minutes=2)),
            _move("reviewing", when=NOW + timedelta(minutes=3)),
            _move("grading", when=NOW + timedelta(minutes=4)),
            _move("merging", when=NOW + timedelta(minutes=5)),
            _move("claimed", sha=CLAIM_SHA, when=NOW + timedelta(minutes=6)),
        ]
    }
    case = _claimed(tmp_path, runs=runs, pushes=[_push(PUSHED, when=NOW + timedelta(minutes=7))])

    # Act
    case.target.execute_loop()
    at_the_old_commit = case.results()
    _commit_again(case)
    case.target.execute_loop()

    # Assert
    assert at_the_old_commit == [earlier]
    [move] = _pushed_move(case)
    assert move.request_id == f"runner:building:{STORY}:{PUSHED}:{_claim_id(case)}"
    assert [result.fields["baseline_revision"] for result in case.results()] == [first, CLAIM_SHA]
    assert len(case.records.paths[DM_INBOX]) == 1


def test_should_read_no_git_head_when_a_parked_run_has_no_live_dev(tmp_path):
    # Arrange: a parked run is neither read nor retried, so it must cost no `git rev-parse` (R1-15-10).
    git = CountingGit(
        refs={"HEAD": HEAD},
        files=_files(head=HEAD),
        changed=(SPEC,),
    )
    runs = {RUN_LOG: [_move("claimed", sha=BASELINE), _move("building"), _move("parked")]}
    case = _case(tmp_path, runs, git=git)

    # Act
    case.target.execute_loop()

    # Assert
    assert (git.refs_read, case.results()) == ([], [])


def test_should_read_no_push_log_when_the_hook_reads_a_building_run(tmp_path):
    # Arrange: the Stop hook has a 2 s budget and a `building` read never uses the pushes (R1-15-5).
    case = _dev(tmp_path)

    # Act
    case.target.execute(SESSION)

    # Assert
    assert case.records.push_reads == 0


def test_should_read_the_push_log_once_when_the_hook_reads_a_claimed_run(tmp_path):
    # Arrange
    case = _claimed(tmp_path)

    # Act
    case.target.execute(SESSION)

    # Assert
    assert case.records.push_reads == 1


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


def test_should_write_nothing_on_the_loop_when_a_live_dev_session_has_no_verdict(tmp_path):
    # Arrange
    session = make_session(DEV_ID, Role.DEV, SESSION, 48211, story_id=STORY)
    runs = {RUN_LOG: [_move("claimed", sha=BASELINE), _move("building")]}
    case = _case(tmp_path, runs, sessions=[session], status="in-progress", locks=FakeLocks(held={SESSION}))

    # Act
    case.target.execute_loop()

    # Assert
    assert case.results() == []


def test_should_stop_the_live_dev_agent_again_when_the_result_already_exists(tmp_path):
    # Arrange
    result = Record.create(
        "runner",
        RESULT,
        f"runner:build:{STORY}:{HEAD[:12]}:0",
        {"story_id": STORY, "status": "in-review", "head": HEAD},
        NOW,
    )
    session = make_session(DEV_ID, Role.DEV, SESSION, 48211, story_id=STORY)
    runs = {RUN_LOG: [_move("claimed", sha=BASELINE), _move("building"), result]}
    case = _case(
        tmp_path,
        runs,
        sessions=[session],
        locks=FakeLocks(held={SESSION}),
        github=FakeBuildGitHub(pull=None),
    )

    # Act
    case.target.execute_loop()
    case.target.execute_loop()

    # Assert
    assert case.bus.commands == [
        StopSessionCommand(DEV_ID, "story-end"),
        StopSessionCommand(DEV_ID, "story-end"),
    ]


def test_should_stop_the_live_dev_agent_again_when_the_run_left_building(tmp_path):
    # Arrange
    result = Record.create(
        "runner",
        RESULT,
        f"runner:build:{STORY}:{HEAD[:12]}:0",
        {"story_id": STORY, "status": "in-review", "head": HEAD},
        NOW,
    )
    session = make_session(DEV_ID, Role.DEV, SESSION, 48211, story_id=STORY)
    runs = {RUN_LOG: [_move("claimed", sha=BASELINE), _move("building"), result, _move("validating")]}
    case = _case(
        tmp_path,
        runs,
        sessions=[session],
        locks=FakeLocks(held={SESSION}),
        github=FakeBuildGitHub(pull=None),
    )

    # Act
    case.target.execute_loop()

    # Assert
    assert case.bus.commands == [StopSessionCommand(DEV_ID, "story-end")]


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


def test_should_write_the_spec_folder_not_a_glob_when_no_spec_file_matches_todo_cli_3(tmp_path):
    # Arrange: J3's made-up `blocked` result named the glob `3-*.md`; the record schema forbids empty.
    quick = "todo-cli.3"
    run_log = f"runs/{quick}/state.jsonl"
    runs = {run_log: [_move("claimed", story_id=quick, sha=BASELINE), _move("building", story_id=quick)]}
    case = _case(tmp_path, runs, story_id=quick, names=(), git=_read_git(files={}))

    # Act
    case.target.execute_loop()

    # Assert
    [result] = case.results(run_log)
    assert (result.fields["status"], result.fields["spec_path"]) == (
        "blocked",
        ".ai-aftifacts/specs/spec-todo-cli/stories",
    )
    assert result.fields["reason"] == (f"Story {quick} has no spec at HEAD {HEAD[:12]}: the build wrote none")
    assert "*" not in result.fields["spec_path"]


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
    class HalfBrokenGit(ReadGit):
        """`status` raises for one Story's worktree, as a locked index would."""

        def current_branch(self, worktree):
            story = OTHER if f"story-{OTHER}" in str(worktree) else STORY
            return f"story/{story}-build"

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
        git=HalfBrokenGit(
            refs={"HEAD": HEAD, f"origin/{BRANCH}": HEAD, f"origin/story/{OTHER}-build": HEAD},
            changed=(other_spec,),
            files=_files((other_spec,)),
        ),
    )
    _worktree(tmp_path, story_id=OTHER, names=(other_spec,))

    # Act
    case.target.execute_loop()

    # Assert
    assert case.results() == []
    assert [result.fields["story_id"] for result in case.results(f"runs/{OTHER}/state.jsonl")] == [OTHER]


def test_should_write_the_result_when_a_setup_branch_and_pr_hold_head(tmp_path):
    # Arrange
    worktree = _worktree(tmp_path, STORY, LAB, "in-review", (SPEC,), ())
    case = _dev(
        tmp_path,
        git=_read_git(branch="setup/ci-workflow"),
        snapshots=_setup_snapshots(worktree),
    )

    # Act
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["head"]) == ("in-review", HEAD)
    assert case.target._github.looked_up == ["setup/ci-workflow"]


def _setup_snapshots(worktree, branch="setup/ci-workflow"):
    return FakeSnapshots(
        {
            "worktrees": [
                {"path": str(worktree), "kind": "setup", "branch": branch, "head": HEAD, "dirty": False}
            ]
        }
    )


def test_should_write_the_result_when_a_recorded_setup_branch_matches_the_worktree(tmp_path):
    # Arrange
    branch = "setup/ci-workflow"
    worktree = _worktree(tmp_path, STORY, LAB, "in-review", (SPEC,), ())
    case = _dev(
        tmp_path,
        git=_read_git(branch=branch),
        snapshots=_setup_snapshots(worktree, branch),
    )

    # Act
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert (result.fields["status"], result.fields["head"]) == ("in-review", HEAD)


def test_should_write_no_result_when_a_setup_branch_is_not_the_recorded_one(tmp_path):
    # Arrange
    worktree = _worktree(tmp_path, STORY, LAB, "in-review", (SPEC,), ())
    case = _dev(
        tmp_path,
        git=_read_git(branch="setup/another-workflow"),
        snapshots=_setup_snapshots(worktree, "setup/ci-workflow"),
    )

    # Act
    case.target.execute_loop()

    # Assert
    assert case.results() == []
    assert case.target._github.looked_up == []


def test_should_wait_when_a_setup_worktrees_record_read_fails_transiently(tmp_path):
    # Arrange
    clock = [NOW]
    case = _dev(
        tmp_path,
        git=_read_git(branch="setup/ci-workflow"),
        snapshots=NamedSnapshots({}, error=OSError("busy")),
        now=lambda: clock[0],
    )

    # Act
    case.target.execute_loop()
    clock[0] = NOW + timedelta(minutes=15)
    case.target.execute_loop()

    # Assert
    assert case.results() == []
    assert case.bus.commands == []
    assert case.target._github.looked_up == []


def test_should_keep_the_pass_when_the_worktrees_record_is_malformed(tmp_path, caplog):
    # Arrange
    case = _dev(
        tmp_path,
        git=_read_git(branch="setup/ci-workflow"),
        snapshots=NamedSnapshots({}, error=ValueError("torn")),
    )

    # Act
    case.target.execute_loop()

    # Assert
    assert case.results() == []
    warnings = [record for record in caplog.records if "worktrees.json" in record.getMessage()]
    assert len(warnings) == 1


def test_should_write_blocked_when_a_setup_record_never_existed(tmp_path):
    # Arrange
    clock = [NOW]
    case = _dev(
        tmp_path,
        git=_read_git(branch="setup/ci-workflow"),
        snapshots=NamedSnapshots({}),
        now=lambda: clock[0],
    )

    # Act
    case.target.execute_loop()
    clock[0] = NOW + timedelta(minutes=15)
    case.target.execute_loop()

    # Assert
    [result] = case.results()
    assert result.fields["status"] == "blocked"
    assert result.fields["reason"] == f"no PR at {HEAD[:12]}"


def test_should_write_nothing_when_a_helper_file_takes_the_prefix_and_the_build_goes_on(tmp_path):
    # Arrange
    helper = f"{ARTIFACTS}/spec-4-5-a-helper.md"
    files = {f"{HEAD}:{helper}": "# Notes\n"} | _files((SPEC,), "in-progress")
    case = _dev(tmp_path, status="in-progress", names=(helper, SPEC), git=_read_git(files=files))

    # Act
    case.target.execute(SESSION)

    # Assert
    assert case.results() == []
