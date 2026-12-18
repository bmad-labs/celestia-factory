import logging
from datetime import UTC, datetime
from pathlib import Path

import pytest

from celestia.modules.delivery.usecases.fakes import FakeRecords
from celestia.modules.github_writes.models.requests.push_branch_request import PushBranchRequest
from celestia.modules.github_writes.usecases.push_own_branch_usecase import PushOwnBranchUseCase
from celestia.modules.observing.usecases.fakes import FakeSnapshots
from celestia.modules.publishing.usecases.fakes import FakeAppToken, FakeGit, token_refused
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PO = Caller("po", Role.PO, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
DEV = Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")
NOW = datetime(2026, 12, 6, 3, 27, 41, tzinfo=UTC)


class FakePushGit(FakeGit):
    """`FakeGit` that keeps the worktree of every push, the one argument `celestia push` must get right."""

    def __init__(self, **options):
        super().__init__(**options)
        self.worktrees = []

    def push(self, worktree, branch, token):
        self.worktrees.append(worktree)
        super().push(worktree, branch, token)


class RecordingPathsGit(FakePushGit):
    """`FakePushGit` that records each changed-paths read, so the range the check uses is visible."""

    def __init__(self, **options):
        super().__init__(**options)
        self.path_calls = []

    def changed_paths(self, path, base, head):
        self.path_calls.append((path, base, head))
        return super().changed_paths(path, base, head)


def _request(caller, branch):
    return PushBranchRequest.from_params({"request_id": "po:push:1", "branch": branch}, caller)


def _git(work, branch="plan/epic-2", refs=None):
    """A git whose work clone holds the caller's worktree on `branch`, with HEAD at a commit."""
    return FakePushGit(
        repositories={work / "po"},
        refs={"HEAD": "c9", f"refs/heads/{branch}": "c9"} if refs is None else refs,
    )


def test_should_push_head_to_the_own_branch_from_the_callers_worktree_when_the_branch_is_own(tmp_path):
    # Arrange
    git = _git(tmp_path)
    target = PushOwnBranchUseCase(git, FakeAppToken(), tmp_path, FakeRecords(), main_branch=MainBranch())

    # Act
    result = target.execute(_request(PO, "plan/epic-2"))

    # Assert
    assert (result.branch, result.sha) == ("plan/epic-2", "c9")
    assert git.calls == [("push", "plan/epic-2", "token1")]
    assert git.worktrees == [tmp_path / "po"]


def test_should_refuse_cf206_and_push_nothing_when_the_branch_is_another_roles(tmp_path):
    # Arrange
    git = _git(tmp_path)
    target = PushOwnBranchUseCase(git, FakeAppToken(), tmp_path, FakeRecords(), main_branch=MainBranch())

    # Act
    act = lambda: target.execute(_request(PO, "retro/epic-1"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.BRANCH_NOT_OWN
    assert git.calls == []


def test_should_refuse_cf206_when_the_branch_is_not_in_the_callers_worktree(tmp_path):
    # Arrange
    git = _git(tmp_path, refs={"HEAD": "c9"})
    target = PushOwnBranchUseCase(git, FakeAppToken(), tmp_path, FakeRecords(), main_branch=MainBranch())

    # Act
    act = lambda: target.execute(_request(PO, "plan/epic-2"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.BRANCH_NOT_OWN
    assert "git switch -c plan/epic-2" in raised.value.message
    assert git.calls == []


def test_should_refuse_cf206_when_the_caller_has_no_worktree_of_its_own(tmp_path):
    # Arrange
    git = FakeGit()
    target = PushOwnBranchUseCase(git, FakeAppToken(), tmp_path, FakeRecords(), main_branch=MainBranch())

    # Act
    act = lambda: target.execute(_request(PO, "plan/epic-2"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.BRANCH_NOT_OWN
    assert git.calls == []


def test_should_push_the_story_branch_of_its_own_story_when_a_dev_agent_pushes(tmp_path):
    # Arrange
    worktree = tmp_path / "lab-1" / "story-1-2"
    parked = tmp_path / "lab-1" / "story-1-5"
    parked.mkdir(parents=True)
    worktree.mkdir(parents=True)
    git = FakePushGit(
        repositories={worktree, parked},
        refs={"HEAD": "c9", "refs/heads/story/1-2-login": "c9"},
    )
    target = PushOwnBranchUseCase(git, FakeAppToken(), tmp_path, FakeRecords(), main_branch=MainBranch())

    # Act
    result = target.execute(_request(DEV, "story/1-2-login"))

    # Assert
    assert result.branch == "story/1-2-login"
    assert git.calls == [("push", "story/1-2-login", "token1")]
    assert git.worktrees == [worktree]


def test_should_refuse_cf206_when_a_dev_agent_pushes_another_story_branch(tmp_path):
    # Arrange
    worktree = tmp_path / "lab-1" / "story-1-2"
    worktree.mkdir(parents=True)
    git = FakeGit(repositories={worktree}, refs={"HEAD": "c9", "refs/heads/story/1-20-login": "c9"})
    target = PushOwnBranchUseCase(git, FakeAppToken(), tmp_path, FakeRecords(), main_branch=MainBranch())

    # Act
    act = lambda: target.execute(_request(DEV, "story/1-20-login"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.BRANCH_NOT_OWN
    assert git.calls == []


def test_should_let_cf503_through_when_github_rejects_the_push(tmp_path):
    # Arrange
    git = _git(tmp_path)
    git.failures["push"] = [FactoryError(ErrorCode.PUSH_REJECTED, "git push: non-fast-forward")]
    target = PushOwnBranchUseCase(git, FakeAppToken(), tmp_path, FakeRecords(), main_branch=MainBranch())

    # Act
    act = lambda: target.execute(_request(PO, "plan/epic-2"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.PUSH_REJECTED


def test_should_renew_the_token_and_push_again_when_github_refuses_it(tmp_path):
    # Arrange
    git = _git(tmp_path)
    git.failures["push"] = [token_refused()]
    target = PushOwnBranchUseCase(git, FakeAppToken(), tmp_path, FakeRecords(), main_branch=MainBranch())

    # Act
    result = target.execute(_request(PO, "plan/epic-2"))

    # Assert
    assert result.sha == "c9"
    assert [call for call in git.calls if call[0] == "push"] == [
        ("push", "plan/epic-2", "token1"),
        ("push", "plan/epic-2", "token2"),
    ]
    assert git.worktrees == [tmp_path / "po", tmp_path / "po"]


def test_should_refuse_cf207_when_the_caller_is_outside_every_factory_session():
    # Arrange
    target = PushBranchRequest

    # Act
    act = lambda: target.from_params({"request_id": "x", "branch": "plan/epic-2"}, Caller())

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY


def test_should_read_the_worktree_from_the_work_clone_when_a_shared_role_pushes(tmp_path):
    # Arrange
    git = _git(tmp_path)
    target = PushOwnBranchUseCase(
        git, FakeAppToken(), Path(tmp_path), FakeRecords(), main_branch=MainBranch()
    )

    # Act
    target.execute(_request(PO, "plan/epic-2"))

    # Assert
    assert git.worktrees == [tmp_path / "po"]


def _setup_snapshots(worktree, branch="setup/ci-workflow", kind="setup"):
    return FakeSnapshots(
        {
            "worktrees": [
                {
                    "path": str(worktree),
                    "kind": kind,
                    "branch": branch,
                    "head": "c9",
                    "dirty": False,
                }
            ]
        }
    )


SETUP_BRANCH = "setup/gitignore-python-and-task-file"
SETUP_PR_SPEC = ".ai-aftifacts/specs/spec-todo-cli/stories/setup-gitignore-python-and-task-file.md"
SECOND_SPEC = ".ai-aftifacts/implementation-artifacts/spec-9-1-second.md"


def _setup_git(worktree, branch=SETUP_BRANCH, changed=(), refs=None):
    """A git whose setup worktree holds `branch`, with `origin/main` at the branch point."""
    return RecordingPathsGit(
        repositories={worktree},
        refs=refs
        or {
            "HEAD": "c9",
            f"refs/heads/{branch}": "c9",
            "origin/main": "m1",
        },
        changed=changed,
    )


def test_should_push_the_recorded_setup_branch_when_a_setup_storys_worktree_owns_it(tmp_path):
    # Arrange
    worktree = tmp_path / "lab-1" / "story-0-1"
    worktree.mkdir(parents=True)
    git = FakePushGit(
        repositories={worktree},
        refs={
            "HEAD": "c9",
            "refs/heads/setup/ci-workflow": "c9",
            "origin/main": "m1",
        },
    )
    target = PushOwnBranchUseCase(
        git, FakeAppToken(), tmp_path, FakeRecords(), _setup_snapshots(worktree), main_branch=MainBranch()
    )

    # Act
    result = target.execute(_request(DEV, "setup/ci-workflow"))

    # Assert
    assert (result.branch, result.sha) == ("setup/ci-workflow", "c9")
    assert git.worktrees == [worktree]


def test_should_refuse_cf202_naming_the_spec_when_a_setup_branch_commits_setup_gitignore_python_and_task_file(
    tmp_path,
):
    # Arrange
    worktree = tmp_path / "lab-1" / "story-0-1"
    worktree.mkdir(parents=True)
    git = _setup_git(worktree, changed=(SETUP_PR_SPEC, ".gitignore"))
    target = PushOwnBranchUseCase(
        git,
        FakeAppToken(),
        tmp_path,
        FakeRecords(),
        _setup_snapshots(worktree, branch=SETUP_BRANCH),
        main_branch=MainBranch(),
    )

    # Act
    act = lambda: target.execute(_request(DEV, SETUP_BRANCH))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.PROTECTED_PATH
    assert raised.value.message == (
        f"`{SETUP_PR_SPEC}` is a Ticket Tree file; a setup branch carries product files only. Drop that "
        "commit from the branch without rewriting history, then push again; the file stays on disk and "
        "uncommitted."
    )
    assert git.path_calls == [(worktree, "origin/main", "HEAD")]
    assert [call for call in git.calls if call[0] == "push"] == []


def test_should_name_every_offender_and_print_no_command_when_the_setup_push_is_refused(tmp_path):
    # Arrange
    worktree = tmp_path / "lab-1" / "story-0-1"
    worktree.mkdir(parents=True)
    git = _setup_git(worktree, changed=(SETUP_PR_SPEC, SECOND_SPEC))
    target = PushOwnBranchUseCase(
        git,
        FakeAppToken(),
        tmp_path,
        FakeRecords(),
        _setup_snapshots(worktree, branch=SETUP_BRANCH),
        main_branch=MainBranch(),
    )

    # Act
    act = lambda: target.execute(_request(DEV, SETUP_BRANCH))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    message = raised.value.message
    assert raised.value.error_code is ErrorCode.PROTECTED_PATH
    assert message == (
        f"`{SETUP_PR_SPEC}`, `{SECOND_SPEC}` are Ticket Tree files; a setup branch carries product "
        "files only. Drop that commit from the branch without rewriting history, then push again; the "
        "files stay on disk and uncommitted."
    )
    assert "git " not in message
    assert "origin/main" not in message


def test_should_push_when_a_setup_branch_touches_product_files_only(tmp_path):
    # Arrange
    worktree = tmp_path / "lab-1" / "story-0-1"
    worktree.mkdir(parents=True)
    git = _setup_git(worktree, changed=("config/stack.toml", ".gitignore"))
    target = PushOwnBranchUseCase(
        git,
        FakeAppToken(),
        tmp_path,
        FakeRecords(),
        _setup_snapshots(worktree, branch=SETUP_BRANCH),
        main_branch=MainBranch(),
    )

    # Act
    result = target.execute(_request(DEV, SETUP_BRANCH))

    # Assert
    assert (result.branch, result.sha) == (SETUP_BRANCH, "c9")
    assert git.calls == [("push", SETUP_BRANCH, "token1")]


def test_should_not_check_paths_when_the_branch_is_a_story_branch(tmp_path):
    # Arrange
    worktree = tmp_path / "lab-1" / "story-1-2"
    worktree.mkdir(parents=True)
    git = RecordingPathsGit(
        repositories={worktree},
        refs={"HEAD": "c9", "refs/heads/story/1-2-login": "c9"},
        changed=(SETUP_PR_SPEC,),
    )
    target = PushOwnBranchUseCase(
        git,
        FakeAppToken(),
        tmp_path,
        FakeRecords(),
        _setup_snapshots(worktree, "story/1-2-login", "story"),
        main_branch=MainBranch(),
    )

    # Act
    result = target.execute(_request(DEV, "story/1-2-login"))

    # Assert
    assert result.sha == "c9"
    assert git.path_calls == []
    assert git.calls == [("push", "story/1-2-login", "token1")]


def test_should_write_no_branch_pushed_record_when_the_push_is_refused(tmp_path):
    # Arrange
    worktree = tmp_path / "lab-1" / "story-0-1"
    worktree.mkdir(parents=True)
    git = _setup_git(worktree, changed=(SETUP_PR_SPEC,))
    records = FakeRecords()
    target = PushOwnBranchUseCase(
        git,
        FakeAppToken(),
        tmp_path,
        records,
        _setup_snapshots(worktree, branch=SETUP_BRANCH),
        main_branch=MainBranch(),
    )

    # Act
    act = lambda: target.execute(_request(DEV, SETUP_BRANCH))

    # Assert
    with pytest.raises(FactoryError):
        act()
    assert records.records("pushes.jsonl") == []


def test_should_refuse_cf604_when_the_setup_branch_has_no_origin_main(tmp_path):
    # Arrange
    worktree = tmp_path / "lab-1" / "story-0-1"
    worktree.mkdir(parents=True)
    git = _setup_git(
        worktree,
        refs={"HEAD": "c9", f"refs/heads/{SETUP_BRANCH}": "c9"},
    )
    target = PushOwnBranchUseCase(
        git,
        FakeAppToken(),
        tmp_path,
        FakeRecords(),
        _setup_snapshots(worktree, branch=SETUP_BRANCH),
        main_branch=MainBranch(),
    )

    # Act
    act = lambda: target.execute(_request(DEV, SETUP_BRANCH))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.CONFIG_MISSING
    assert raised.value.message == "origin has no `main` branch; fetch it and push again"
    assert git.calls == []


def test_should_diff_from_the_configured_branch_when_main_branch_names_another_branch(tmp_path):
    # Arrange
    worktree = tmp_path / "lab-1" / "story-0-1"
    worktree.mkdir(parents=True)
    git = _setup_git(worktree, refs={"HEAD": "c9", f"refs/heads/{SETUP_BRANCH}": "c9", "origin/idea/x": "m1"})
    target = PushOwnBranchUseCase(
        git,
        FakeAppToken(),
        tmp_path,
        FakeRecords(),
        _setup_snapshots(worktree, branch=SETUP_BRANCH),
        main_branch=MainBranch("idea/x"),
    )

    # Act
    target.execute(_request(DEV, SETUP_BRANCH))

    # Assert
    assert git.path_calls == [(worktree, "origin/idea/x", "HEAD")]


def test_should_refuse_cf604_naming_the_configured_branch_when_the_setup_branch_has_no_origin_of_it(tmp_path):
    # Arrange
    worktree = tmp_path / "lab-1" / "story-0-1"
    worktree.mkdir(parents=True)
    git = _setup_git(worktree, refs={"HEAD": "c9", f"refs/heads/{SETUP_BRANCH}": "c9", "origin/main": "m1"})
    target = PushOwnBranchUseCase(
        git,
        FakeAppToken(),
        tmp_path,
        FakeRecords(),
        _setup_snapshots(worktree, branch=SETUP_BRANCH),
        main_branch=MainBranch("idea/x"),
    )

    # Act
    act = lambda: target.execute(_request(DEV, SETUP_BRANCH))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.message == "origin has no `idea/x` branch; fetch it and push again"


def test_should_refuse_cf206_when_a_setup_worktree_pushes_another_setup_branch(tmp_path):
    # Arrange
    worktree = tmp_path / "lab-1" / "story-0-1"
    worktree.mkdir(parents=True)
    git = FakePushGit(
        repositories={worktree},
        refs={"HEAD": "c9", "refs/heads/setup/other-workflow": "c9"},
    )
    target = PushOwnBranchUseCase(
        git, FakeAppToken(), tmp_path, FakeRecords(), _setup_snapshots(worktree), main_branch=MainBranch()
    )

    # Act
    act = lambda: target.execute(_request(DEV, "setup/other-workflow"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.BRANCH_NOT_OWN
    assert git.calls == []


def test_should_refuse_cf206_when_a_setup_worktree_pushes_a_story_branch(tmp_path):
    # Arrange
    worktree = tmp_path / "lab-1" / "story-0-1"
    worktree.mkdir(parents=True)
    git = FakePushGit(
        repositories={worktree},
        refs={"HEAD": "c9", "refs/heads/story/0-1-login": "c9"},
    )
    target = PushOwnBranchUseCase(
        git, FakeAppToken(), tmp_path, FakeRecords(), _setup_snapshots(worktree), main_branch=MainBranch()
    )

    # Act
    act = lambda: target.execute(_request(DEV, "story/0-1-login"))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.BRANCH_NOT_OWN
    assert git.calls == []


def test_should_write_a_branch_pushed_record_when_a_push_succeeds(tmp_path):
    # Arrange
    worktree = tmp_path / "lab-1" / "story-1-2"
    worktree.mkdir(parents=True)
    git = FakePushGit(
        repositories={worktree},
        refs={"HEAD": "c9", "refs/heads/story/1-2-login": "c9"},
    )
    records = FakeRecords()
    target = PushOwnBranchUseCase(
        git, FakeAppToken(), tmp_path, records, now=lambda: NOW, main_branch=MainBranch()
    )
    request = PushBranchRequest.from_params(
        {"request_id": "lab-1-dev:push:1-2:abc", "branch": "story/1-2-login"}, DEV
    )

    # Act
    target.execute(request)

    # Assert
    [record] = records.records("pushes.jsonl")
    assert record.kind == "branch.pushed"
    assert record.fields == {"branch": "story/1-2-login", "sha": "c9", "story_id": "1-2"}
    assert (record.agent, record.request_id) == ("lab-1-dev", "lab-1-dev:push:1-2:abc")


def test_should_write_no_second_record_when_the_same_request_id_is_pushed_again(tmp_path):
    # Arrange
    worktree = tmp_path / "lab-1" / "story-1-2"
    worktree.mkdir(parents=True)
    git = FakePushGit(
        repositories={worktree},
        refs={"HEAD": "c9", "refs/heads/story/1-2-login": "c9"},
    )
    records = FakeRecords()
    target = PushOwnBranchUseCase(
        git, FakeAppToken(), tmp_path, records, now=lambda: NOW, main_branch=MainBranch()
    )
    request = PushBranchRequest.from_params(
        {"request_id": "lab-1-dev:push:1-2:abc", "branch": "story/1-2-login"}, DEV
    )

    # Act
    target.execute(request)
    target.execute(request)

    # Assert
    assert len(records.records("pushes.jsonl")) == 1


def test_should_omit_story_id_when_a_shared_agent_pushes_its_own_branch(tmp_path):
    # Arrange
    git = _git(tmp_path)
    records = FakeRecords()
    target = PushOwnBranchUseCase(
        git, FakeAppToken(), tmp_path, records, now=lambda: NOW, main_branch=MainBranch()
    )

    # Act
    target.execute(_request(PO, "plan/epic-2"))

    # Assert
    [record] = records.records("pushes.jsonl")
    assert "story_id" not in record.fields


def test_should_record_the_head_commit_when_head_differs_from_the_branch_ref(tmp_path):
    # Arrange
    worktree = tmp_path / "lab-1" / "story-1-2"
    worktree.mkdir(parents=True)
    git = FakePushGit(
        repositories={worktree},
        refs={"HEAD": "other", "refs/heads/story/1-2-login": "c9"},
    )
    records = FakeRecords()
    target = PushOwnBranchUseCase(
        git, FakeAppToken(), tmp_path, records, now=lambda: NOW, main_branch=MainBranch()
    )

    # Act
    result = target.execute(_request(DEV, "story/1-2-login"))

    # Assert
    [record] = records.records("pushes.jsonl")
    assert (result.sha, record.fields["sha"]) == ("other", "other")


def test_should_report_the_push_as_done_when_the_record_write_fails(tmp_path, caplog):
    # Arrange
    worktree = tmp_path / "lab-1" / "story-1-2"
    worktree.mkdir(parents=True)
    git = FakePushGit(
        repositories={worktree},
        refs={"HEAD": "c9", "refs/heads/story/1-2-login": "c9"},
    )
    records = FakeRecords()
    records.failures["pushes.jsonl"] = [OSError("the disk is full")]
    target = PushOwnBranchUseCase(
        git, FakeAppToken(), tmp_path, records, now=lambda: NOW, main_branch=MainBranch()
    )

    # Act
    with caplog.at_level(logging.WARNING):
        result = target.execute(_request(DEV, "story/1-2-login"))

    # Assert
    assert result.sha == "c9"
    assert "succeeded" in caplog.text and "c9" in caplog.text


def test_should_say_the_push_succeeded_when_the_store_refuses_the_record(tmp_path, caplog):
    # Arrange
    worktree = tmp_path / "lab-1" / "story-1-2"
    worktree.mkdir(parents=True)
    git = FakePushGit(
        repositories={worktree},
        refs={"HEAD": "c9", "refs/heads/story/1-2-login": "c9"},
    )
    records = FakeRecords()
    records.failures["pushes.jsonl"] = [FactoryError(ErrorCode.REQUEST_ID_REUSED, "request id reused")]
    target = PushOwnBranchUseCase(
        git, FakeAppToken(), tmp_path, records, now=lambda: NOW, main_branch=MainBranch()
    )

    # Act
    with caplog.at_level(logging.WARNING):
        result = target.execute(_request(DEV, "story/1-2-login"))

    # Assert
    assert result.sha == "c9"
    assert "succeeded" in caplog.text and "new request_id" in caplog.text
