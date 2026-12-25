import base64
import subprocess
import tarfile
from pathlib import Path

import pytest

from celestia.shared.api.impl.git_cli_api import ISOLATED_ENVIRONMENT, GitCliApi
from celestia.shared.api.impl.git_test_repos import make_origin, push_change, run_git
from celestia.shared.domain.rules.diff_paths import changes
from celestia.shared.domain.rules.protected_path import setup_pr_offenders
from celestia.shared.domain.types.app_identity import AppIdentity
from celestia.shared.domain.types.file_change import FileChange
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

TOKEN = "ghs_secret"
AUTHOR = AppIdentity("celestia-factory", 4242)
SAFETY_FLAGS = [
    "-c",
    "core.hooksPath=/dev/null",
    "-c",
    "core.fsmonitor=false",
    "-c",
    "credential.helper=",
    "-c",
    "commit.gpgsign=false",
]
STATE = Path("/home/gate/state")


class FakeRun:
    """Answers every git call with the next (returncode, stdout, stderr) and records the calls."""

    def __init__(self, *answers):
        self.answers = list(answers)
        self.calls = []

    def __call__(self, argv, **options):
        self.calls.append((argv, options))
        answer = self.answers.pop(0) if self.answers else (0, "", "")
        if isinstance(answer, BaseException):
            raise answer
        return subprocess.CompletedProcess(argv, *answer)


def test_should_pass_safety_flags_and_isolated_config_when_any_command_runs():
    # Arrange
    mock_run = FakeRun()
    target = GitCliApi(mock_run, environment={"PATH": "/usr/bin"})

    # Act
    target.clone("https://github.com/acme/shop.git", Path("/home/gate"), TOKEN)
    target.fetch(STATE, TOKEN)
    target.status(STATE)
    target.commit_all(STATE, "state", AUTHOR)
    target.push(STATE, "factory/state", TOKEN)

    # Assert
    calls = mock_run.calls
    assert all(argv[: 1 + len(SAFETY_FLAGS)] == ["git", *SAFETY_FLAGS] for argv, _ in calls)
    assert all(
        options["env"].items() >= {"PATH": "/usr/bin", **ISOLATED_ENVIRONMENT}.items() for _, options in calls
    )
    assert all("config" not in argv for argv, _ in calls)
    assert all(options["timeout"] == 120 for _, options in calls)


def test_should_send_the_token_in_the_call_environment_and_not_in_argv_when_pushing():
    # Arrange
    mock_run = FakeRun()
    target = GitCliApi(mock_run, environment={})
    header = base64.b64encode(f"x-access-token:{TOKEN}".encode()).decode()

    # Act
    target.push(STATE, "factory/state", TOKEN)

    # Assert
    [(argv, options)] = mock_run.calls
    assert argv[len(SAFETY_FLAGS) + 1 :] == [
        "-C",
        str(STATE),
        "push",
        "origin",
        "HEAD:refs/heads/factory/state",
    ]
    assert not any(TOKEN in part or header in part for part in argv)
    assert options["env"]["GIT_CONFIG_COUNT"] == "1"
    assert options["env"]["GIT_CONFIG_KEY_0"] == "http.https://github.com/.extraheader"
    assert options["env"]["GIT_CONFIG_VALUE_0"] == f"AUTHORIZATION: basic {header}"


def test_should_drop_inherited_git_variables_when_the_environment_is_built():
    # Arrange
    mock_run = FakeRun()
    inherited = {"PATH": "/usr/bin", "GIT_DIR": "/elsewhere", "GIT_AUTHOR_NAME": "User", "GIT_ASKPASS": "x"}
    target = GitCliApi(mock_run, environment=inherited)

    # Act
    target.status(STATE)

    # Assert
    [(_, options)] = mock_run.calls
    assert options["env"] == {"PATH": "/usr/bin", **ISOLATED_ENVIRONMENT}


def test_should_commit_as_the_app_bot_when_commit_all_runs():
    # Arrange
    mock_run = FakeRun()
    target = GitCliApi(mock_run, environment={})

    # Act
    target.commit_all(STATE, "state", AUTHOR)

    # Assert
    commit_argv = mock_run.calls[1][0]
    assert commit_argv[len(SAFETY_FLAGS) + 1 :] == [
        "-c",
        "user.name=celestia-factory[bot]",
        "-c",
        "user.email=4242+celestia-factory[bot]@users.noreply.github.com",
        "-C",
        str(STATE),
        "commit",
        "--quiet",
        "-m",
        "state",
    ]


@pytest.mark.parametrize(
    ("answer", "expected"),
    [
        ((1, "", " ! [rejected] HEAD -> factory/state (non-fast-forward)"), ErrorCode.PUSH_REJECTED),
        ((1, "", " ! [rejected] HEAD -> factory/state (fetch first)"), ErrorCode.PUSH_REJECTED),
        ((128, "", "fatal: could not read Username for 'https://github.com'"), ErrorCode.GITHUB_REJECTED),
        (
            (128, "", "fatal: unable to access: The requested URL returned error: 403"),
            ErrorCode.GITHUB_REJECTED,
        ),
        (
            (1, "", " ! [remote rejected] HEAD -> factory/state (protected branch hook declined)"),
            ErrorCode.GITHUB_REJECTED,
        ),
        ((128, "", "remote: Repository not found."), ErrorCode.GITHUB_REJECTED),
        (
            (128, "", "fatal: unable to access: Could not resolve host: github.com"),
            ErrorCode.GITHUB_UNAVAILABLE,
        ),
        (subprocess.TimeoutExpired("git", 120), ErrorCode.GITHUB_UNAVAILABLE),
    ],
)
def test_should_map_the_failure_to_its_code_when_a_push_fails(answer, expected):
    # Arrange
    target = GitCliApi(FakeRun(answer), environment={})

    # Act
    act = lambda: target.push(STATE, "factory/state", TOKEN)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is expected
    assert TOKEN not in raised.value.message


def test_should_name_the_command_with_cf999_when_a_local_command_times_out():
    # Arrange
    target = GitCliApi(FakeRun(subprocess.TimeoutExpired("git", 120)), environment={})

    # Act
    act = lambda: target.commit_all(STATE, "state", AUTHOR)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN
    assert raised.value.message == "git add timed out"


def test_should_remove_the_partial_clone_when_the_clone_fails(tmp_path):
    # Arrange
    gate = tmp_path / "gate"

    def mock_run(argv, **options):
        (gate / ".git").mkdir(parents=True)
        raise subprocess.TimeoutExpired("git", 120)

    target = GitCliApi(mock_run, environment={})

    # Act
    act = lambda: target.clone("https://github.com/acme/shop.git", gate, TOKEN)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.GITHUB_UNAVAILABLE
    assert not gate.exists()


def test_should_abort_and_raise_cf503_when_the_rebase_conflicts():
    # Arrange
    mock_run = FakeRun((1, "", "CONFLICT (content)"), (0, "", ""))
    target = GitCliApi(mock_run, environment={})

    # Act
    act = lambda: target.rebase(STATE, "origin/factory/state", AUTHOR)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.PUSH_REJECTED
    assert [argv[-2:] for argv, _ in mock_run.calls] == [
        ["rebase", "origin/factory/state"],
        ["rebase", "--abort"],
    ]


def test_should_abort_and_raise_cf999_when_the_merge_fails_with_no_conflict():
    # Arrange
    mock_run = FakeRun((128, "", "fatal: refusing to merge unrelated histories"), (0, "", ""), (128, "", ""))
    target = GitCliApi(mock_run, environment={})

    # Act
    act = lambda: target.merge(STATE, "origin/main", AUTHOR)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN
    assert "unrelated histories" in raised.value.message
    assert [argv[-2:] for argv, _ in mock_run.calls] == [
        ["--no-edit", "origin/main"],
        ["--diff-filter=U", "-z"],
        ["merge", "--abort"],
    ]


def test_should_raise_cf999_and_abort_when_merge_keeping_ours_cannot_start():
    # Arrange
    mock_run = FakeRun((128, "", "fatal: refusing to merge unrelated histories"), (0, "", ""), (128, "", ""))
    target = GitCliApi(mock_run, environment={})

    # Act
    act = lambda: target.merge_keeping_ours(STATE, "origin/main", ("a.md",), AUTHOR)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN
    assert "unrelated histories" in raised.value.message
    assert [argv[-2:] for argv, _ in mock_run.calls] == [
        ["--no-commit", "origin/main"],
        ["--diff-filter=U", "-z"],
        ["merge", "--abort"],
    ]


PR_159_SPEC = ".ai-aftifacts/specs/spec-todo-cli/stories/setup-gitignore-python-and-task-file.md"


def _conflicted_merge(tmp_path, origin, spec, staging_text, main_text):
    """A gate clone whose `merge/` worktree is on `origin/staging`, plus `main`'s competing commit."""
    push_change(origin, "staging", spec, staging_text, tmp_path / "staging-commit")
    push_change(origin, "main", spec, main_text, tmp_path / "main-commit")
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    target.fetch(gate, TOKEN)
    target.worktree_add_detached(gate, gate / "merge", "origin/staging")
    return target, gate / "merge"


def test_should_merge_main_into_staging_when_pr_159_added_the_story_spec_staging_holds(tmp_path, origin):
    # Arrange
    staging_text = "# Plan\n" + "plan line\n" * 42
    main_text = staging_text + "\n## Implementation Notes\n\nWrite the .gitignore.\n"
    target, merge = _conflicted_merge(tmp_path, origin, PR_159_SPEC, staging_text, main_text)
    push_change(origin, "main", ".gitignore", "*.pyc\n", tmp_path / "gitignore-commit")
    target.fetch(tmp_path / "gate", TOKEN)

    # Act
    left = target.merge_keeping_ours(merge, "origin/main", (PR_159_SPEC,), AUTHOR)

    # Assert
    assert left == []
    assert (merge / PR_159_SPEC).read_text() == staging_text
    assert (merge / ".gitignore").read_text() == "*.pyc\n"
    assert PR_159_SPEC in run_git("log", "-1", "--format=%s", cwd=merge)


def test_should_keep_ours_for_the_named_paths_when_merge_keeping_ours_runs(tmp_path, origin):
    # Arrange
    target, merge = _conflicted_merge(tmp_path, origin, "docs/guide.md", "staging side\n", "main side\n")
    push_change(origin, "main", "new.txt", "new\n", tmp_path / "new-commit")
    target.fetch(tmp_path / "gate", TOKEN)

    # Act
    left = target.merge_keeping_ours(merge, "origin/main", ("docs/guide.md",), AUTHOR)

    # Assert
    assert left == []
    assert (merge / "docs/guide.md").read_text() == "staging side\n"
    assert (merge / "new.txt").read_text() == "new\n"
    assert run_git("status", "--porcelain", cwd=merge) == ""


def test_should_keep_staging_side_when_the_ticket_tree_path_is_deleted_on_staging(tmp_path, origin):
    # Arrange
    spec = ".ai-aftifacts/implementation-artifacts/spec-4-2-ci.md"
    push_change(origin, "main", spec, "plan\n", tmp_path / "main-add")
    scratch = tmp_path / "staging-delete"
    run_git("clone", "--quiet", str(origin), str(scratch))
    run_git("checkout", "--quiet", "-b", "staging", "origin/main", cwd=scratch)
    (scratch / spec).unlink()
    run_git("add", "--all", cwd=scratch)
    run_git("commit", "--quiet", "-m", "delete the spec", cwd=scratch)
    run_git("push", "--quiet", "origin", "staging", cwd=scratch)
    push_change(origin, "main", spec, "plan\n\nnotes\n", tmp_path / "main-change")
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    target.fetch(gate, TOKEN)
    target.worktree_add_detached(gate, gate / "merge", "origin/staging")
    merge = gate / "merge"

    # Act
    left = target.merge_keeping_ours(merge, "origin/main", (spec,), AUTHOR)

    # Assert
    assert left == []
    assert (merge / spec).exists() is False
    assert run_git("status", "--porcelain", cwd=merge) == ""


NON_ASCII_SPEC = ".ai-aftifacts/specs/spec-todo-cli/stories/café-setup.md"


def test_should_keep_a_live_file_when_a_named_path_is_not_unmerged(tmp_path, origin):
    # Arrange
    push_change(origin, "main", "keep.md", "live\n", tmp_path / "keep-commit")
    target, merge = _conflicted_merge(tmp_path, origin, "docs/conflict.md", "staging side\n", "main side\n")

    # Act
    left = target.merge_keeping_ours(merge, "origin/main", ("docs/conflict.md", "keep.md"), AUTHOR)

    # Assert
    assert left == []
    assert (merge / "keep.md").read_text() == "live\n"
    assert (merge / "docs/conflict.md").read_text() == "staging side\n"


def test_should_name_only_the_kept_paths_when_a_named_path_is_not_unmerged(tmp_path, origin):
    # Arrange
    push_change(origin, "main", "keep.md", "live\n", tmp_path / "keep-commit")
    target, merge = _conflicted_merge(tmp_path, origin, "docs/conflict.md", "staging side\n", "main side\n")

    # Act
    target.merge_keeping_ours(merge, "origin/main", ("docs/conflict.md", "keep.md"), AUTHOR)

    # Assert
    assert run_git("log", "-1", "--format=%s", cwd=merge).strip() == (
        "Merge main into staging; keep staging's Ticket Tree for docs/conflict.md"
    )


def test_should_answer_the_raw_path_when_a_conflict_path_holds_a_non_ascii_name(tmp_path, origin):
    # Arrange
    target, merge = _conflicted_merge(tmp_path, origin, NON_ASCII_SPEC, "staging\n", "main\n")

    # Act
    conflicts = target.merge(merge, "origin/main", AUTHOR)

    # Assert
    assert conflicts == [NON_ASCII_SPEC]
    assert setup_pr_offenders(conflicts, DEFAULT_LAYOUT) == (NON_ASCII_SPEC,)


def test_should_not_delete_the_path_when_checkout_ours_fails():
    # Arrange
    calls = []

    def mock_run(argv, **options):
        calls.append((argv, options))
        if "ls-files" in argv:
            return subprocess.CompletedProcess(argv, 0, "100644 aaaa 2\ta.md\0", "")
        if "checkout" in argv:
            return subprocess.CompletedProcess(
                argv, 128, "", "error: unable to unlink 'a.md': Permission denied"
            )
        if "diff" in argv:
            return subprocess.CompletedProcess(argv, 0, "a.md\0", "")
        if "merge" in argv:
            return subprocess.CompletedProcess(argv, 1, "", "CONFLICT (content)")
        return subprocess.CompletedProcess(argv, 0, "", "")

    target = GitCliApi(mock_run, environment={})

    # Act
    act = lambda: target.merge_keeping_ours(STATE, "origin/main", ("a.md",), AUTHOR)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN
    assert "Permission denied" in raised.value.message
    assert not any("rm" in argv for argv, _ in calls)


def test_should_raise_cf999_when_the_delete_cannot_be_staged():
    # Arrange
    def mock_run(argv, **options):
        if "ls-files" in argv:
            return subprocess.CompletedProcess(argv, 0, "", "")
        if "diff" in argv:
            return subprocess.CompletedProcess(argv, 0, "a.md\0", "")
        if "merge" in argv:
            return subprocess.CompletedProcess(argv, 1, "", "CONFLICT (content)")
        if "rm" in argv:
            return subprocess.CompletedProcess(argv, 1, "", "error: unable to unlink 'a.md'")
        return subprocess.CompletedProcess(argv, 0, "", "")

    target = GitCliApi(mock_run, environment={})

    # Act
    act = lambda: target.merge_keeping_ours(STATE, "origin/main", ("a.md",), AUTHOR)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.UNKNOWN
    assert "unable to unlink" in raised.value.message


def test_should_return_the_path_left_unmerged_when_only_one_named_path_is_resolved(tmp_path, origin):
    # Arrange
    push_change(origin, "staging", "docs/a.md", "staging a\n", tmp_path / "staging-a")
    push_change(origin, "staging", "docs/b.md", "staging b\n", tmp_path / "staging-b")
    push_change(origin, "main", "docs/a.md", "main a\n", tmp_path / "main-a")
    push_change(origin, "main", "docs/b.md", "main b\n", tmp_path / "main-b")
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    target.fetch(gate, TOKEN)
    target.worktree_add_detached(gate, gate / "merge", "origin/staging")
    merge = gate / "merge"

    # Act
    left = target.merge_keeping_ours(merge, "origin/main", ("docs/a.md",), AUTHOR)

    # Assert
    assert left == ["docs/b.md"]
    assert run_git("status", "--porcelain", cwd=merge) == ""


def test_should_commit_the_merge_when_merge_keeping_ours_meets_no_conflict(tmp_path, origin):
    # Arrange
    push_change(origin, "staging", "staging.txt", "staging\n", tmp_path / "staging-commit")
    push_change(origin, "main", "main.txt", "main\n", tmp_path / "main-commit")
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    target.fetch(gate, TOKEN)
    target.worktree_add_detached(gate, gate / "merge", "origin/staging")
    merge = gate / "merge"

    # Act
    left = target.merge_keeping_ours(merge, "origin/main", (), AUTHOR)

    # Assert
    assert left == []
    assert (merge / "main.txt").read_text() == "main\n"
    assert run_git("log", "-1", "--format=%s", cwd=merge).strip() == "Merge main into staging"
    assert run_git("status", "--porcelain", cwd=merge) == ""


def test_should_commit_nothing_when_merge_keeping_ours_finds_the_ref_already_merged(tmp_path, origin):
    # Arrange
    push_change(origin, "main", "main.txt", "main\n", tmp_path / "main-commit")
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    target.fetch(gate, TOKEN)
    target.worktree_add_detached(gate, gate / "merge", "origin/main")
    merge = gate / "merge"

    # Act
    left = target.merge_keeping_ours(merge, "origin/main", (), AUTHOR)

    # Assert
    assert left == []
    assert run_git("log", "-1", "--format=%s", cwd=merge).strip() == "change main.txt"


def test_should_keep_the_path_when_a_name_repeats_in_the_named_paths(tmp_path, origin):
    # Arrange
    target, merge = _conflicted_merge(tmp_path, origin, "docs/guide.md", "staging side\n", "main side\n")

    # Act
    left = target.merge_keeping_ours(merge, "origin/main", ("docs/guide.md", "docs/guide.md"), AUTHOR)

    # Assert
    assert left == []
    assert (merge / "docs/guide.md").read_text() == "staging side\n"


@pytest.fixture
def origin(tmp_path):
    return make_origin(tmp_path)


def test_should_start_a_parentless_empty_branch_in_a_worktree_when_no_state_branch_exists(tmp_path, origin):
    # Arrange
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)

    # Act
    target.create_root_branch(gate, "factory/state", "factory state", AUTHOR)
    target.worktree_add(gate, gate / "state", "factory/state", None)

    # Assert
    assert sorted(path.name for path in gate.iterdir()) == [".git", "state"]
    assert sorted(path.name for path in (gate / "state").iterdir()) == [".git"]
    log = run_git("log", "--format=%P|%T|%an <%ae>|%s", cwd=gate / "state")
    assert log == (
        "|4b825dc642cb6eb9a060e54bf8d69288fbee4904|"
        "celestia-factory[bot] <4242+celestia-factory[bot]@users.noreply.github.com>|factory state\n"
    )
    assert TOKEN not in (gate / ".git/config").read_text()


def test_should_check_out_the_remote_branch_when_origin_has_factory_state(tmp_path, origin):
    # Arrange
    run_git("branch", "factory/state", "main", cwd=origin)
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)

    # Act
    target.worktree_add(gate, gate / "state", "factory/state", "origin/factory/state")

    # Assert
    assert target.ref_sha(gate / "state", "HEAD") == target.ref_sha(gate, "refs/remotes/origin/factory/state")
    assert target.ref_sha(gate, "refs/heads/nothing") is None


def test_should_report_restore_and_commit_changes_when_the_state_worktree_changes(tmp_path, origin):
    # Arrange
    gate = tmp_path / "gate"
    state = gate / "state"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    target.create_root_branch(gate, "factory/state", "factory state", AUTHOR)
    target.worktree_add(gate, state, "factory/state", None)
    (state / ".factory/runs").mkdir(parents=True)
    (state / ".factory/control.json").write_text("{}\n")
    (state / ".factory/budget.json").write_text("{}\n")
    target.commit_all(state, "state", AUTHOR)
    (state / ".factory/control.json").write_text('{"paused": true}\n')
    (state / ".factory/budget.json").unlink()
    (state / ".factory/runs/log.jsonl").write_text("{}\n")

    # Act
    changes = sorted(target.status(state), key=lambda change: change.path)
    target.restore(state, ".factory/budget.json")
    commit = target.commit_all(state, "state 2", AUTHOR)

    # Assert
    assert changes == [
        FileChange(".factory/budget.json", tracked=True, deleted=True),
        FileChange(".factory/control.json", tracked=True, deleted=False),
        FileChange(".factory/runs/log.jsonl", tracked=False, deleted=False),
    ]
    assert (state / ".factory/budget.json").exists()
    assert target.status(state) == []
    assert target.ref_sha(state, "HEAD") == commit


@pytest.fixture
def state(tmp_path, origin):
    """The gate clone with `state/` on a new root branch, as PrepareStateUseCase leaves it."""
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    target.create_root_branch(gate, "factory/state", "factory state", AUTHOR)
    target.worktree_add(gate, gate / "state", "factory/state", None)
    return gate / "state"


def test_should_report_a_staged_new_file_as_untracked_when_status_runs(state):
    # Arrange
    (state / "new.json").write_text("{}\n")
    run_git("add", "new.json", cwd=state)
    target = GitCliApi()

    # Act
    result = target.status(state)

    # Assert
    assert result == [FileChange("new.json", tracked=False, deleted=False)]


def test_should_replay_the_local_commit_as_the_bot_when_rebasing_onto_a_moved_origin(state):
    # Arrange
    target = GitCliApi()
    (state / "theirs.json").write_text("{}\n")
    theirs = target.commit_all(state, "theirs", AUTHOR)
    run_git("update-ref", "refs/remotes/origin/factory/state", theirs, cwd=state)
    run_git("reset", "--quiet", "--hard", "HEAD~1", cwd=state)
    (state / "ours.json").write_text("{}\n")
    target.commit_all(state, "ours", AUTHOR)

    # Act
    target.rebase(state, "origin/factory/state", AUTHOR)

    # Assert
    log = run_git("log", "--format=%s|%cn <%ce>", cwd=state).splitlines()
    assert log == [
        "ours|celestia-factory[bot] <4242+celestia-factory[bot]@users.noreply.github.com>",
        "theirs|celestia-factory[bot] <4242+celestia-factory[bot]@users.noreply.github.com>",
        "factory state|celestia-factory[bot] <4242+celestia-factory[bot]@users.noreply.github.com>",
    ]


def test_should_return_origin_url_when_repo_has_a_remote(tmp_path, origin):
    # Arrange
    checkout = tmp_path / "checkout"
    run_git("clone", "--quiet", str(origin), str(checkout))
    target = GitCliApi()

    # Act
    result = target.remote_url(checkout)

    # Assert
    assert result == str(origin)


SSH_CONFIG_OF_ALIAS = "user git\nhostname github.com\nport 22\n"


@pytest.mark.parametrize(
    ("remote", "ssh_config", "expected"),
    [
        ("git@work.github.com:acme/shop.git", SSH_CONFIG_OF_ALIAS, "git@github.com:acme/shop.git"),
        (
            "ssh://git@work.github.com/acme/shop.git",
            SSH_CONFIG_OF_ALIAS,
            "ssh://git@github.com/acme/shop.git",
        ),
        (
            "git@work.github.com:acme/shop.git",
            "hostname ssh.github.com\nport 443\n",
            "git@github.com:acme/shop.git",
        ),
    ],
)
def test_should_write_the_host_as_github_when_origin_uses_an_ssh_alias_of_github(
    remote, ssh_config, expected
):
    # Arrange
    mock_run = FakeRun((0, f"{remote}\n", ""), (0, ssh_config, ""))
    target = GitCliApi(mock_run, environment={})

    # Act
    result = target.remote_url(STATE)

    # Assert
    assert result == expected
    assert mock_run.calls[1][0] == ["ssh", "-G", "work.github.com"]
    assert mock_run.calls[1][1]["stdin"] is subprocess.DEVNULL
    assert mock_run.calls[1][1]["timeout"] == 10


@pytest.mark.parametrize(
    "ssh_answer",
    [
        (0, "user git\nhostname gitlab.com\n", ""),
        (255, "", "ssh: Could not resolve hostname"),
        OSError("ssh not found"),
        subprocess.TimeoutExpired("ssh", 120),
    ],
)
def test_should_keep_the_url_as_read_when_the_ssh_host_is_not_github(ssh_answer):
    # Arrange
    remote = "git@work.example.com:acme/shop.git"
    target = GitCliApi(FakeRun((0, f"{remote}\n", ""), ssh_answer), environment={})

    # Act
    result = target.remote_url(STATE)

    # Assert
    assert result == remote


@pytest.mark.parametrize(
    "remote",
    [
        "git@github.com:acme/shop.git",
        "https://github.com/acme/shop.git",
        "https://user@work.github.com/acme/shop.git",
        "git@-oProxyCommand=x:acme/shop.git",
        "/srv/shop.git",
    ],
)
def test_should_not_call_ssh_when_origin_is_not_an_ssh_alias(remote):
    # Arrange
    mock_run = FakeRun((0, f"{remote}\n", ""))
    target = GitCliApi(mock_run, environment={})

    # Act
    result = target.remote_url(STATE)

    # Assert
    assert result == remote
    assert len(mock_run.calls) == 1


def test_should_return_none_when_folder_has_no_origin(tmp_path):
    # Arrange
    target = GitCliApi()

    # Act
    result = target.remote_url(tmp_path)

    # Assert
    assert result is None


def test_should_clone_from_the_local_repo_and_point_origin_at_github_when_cloning_locally(tmp_path, origin):
    # Arrange
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    url = "https://github.com/acme/shop.git"

    # Act
    target.clone_local(gate, tmp_path / "work", url)

    # Assert
    assert target.remote_url(tmp_path / "work") == url
    assert target.ref_sha(tmp_path / "work", "refs/remotes/origin/main") == target.ref_sha(
        gate, "refs/heads/main"
    )


def test_should_name_the_tree_of_a_folder_and_archive_it_when_main_holds_a_runtime(tmp_path, origin):
    # Arrange
    scratch = tmp_path / "scratch"
    runtime_sha = push_change(origin, "main", ".factory-runtime/VERSION", "6.5.0\n", scratch)
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    target.fetch(gate, TOKEN)

    # Act
    tree = target.tree_sha(gate, "refs/remotes/origin/main:.factory-runtime")
    archive = tmp_path / "runtime.tar"
    target.archive(gate, tree, archive)

    # Assert
    assert tree is not None and len(tree) == 40
    assert tree == run_git("rev-parse", f"{runtime_sha}:.factory-runtime", cwd=gate).strip()
    with tarfile.open(archive) as tar:
        assert tar.getnames() == ["VERSION"]
    assert target.tree_sha(gate, "refs/remotes/origin/main:.nowhere") is None
    assert target.tree_sha(gate, "refs/remotes/origin/nowhere:.factory-runtime") is None


def test_should_answer_the_branch_point_and_changed_paths_when_a_plan_branch_diverged(tmp_path, origin):
    # Arrange
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    base = target.ref_sha(gate, "refs/remotes/origin/main")
    head = push_change(
        origin,
        "plan/epic-3",
        ".ai-aftifacts/implementation-artifacts/factory-plan.yaml",
        "version: 1\n",
        tmp_path / "scratch",
    )
    target.fetch(gate, TOKEN)

    # Act
    branch_point = target.merge_base(gate, "origin/main", "origin/plan/epic-3")
    paths = target.changed_paths(gate, "origin/main", head)

    # Assert
    assert branch_point == base
    assert paths == (".ai-aftifacts/implementation-artifacts/factory-plan.yaml",)


def test_should_answer_the_file_text_when_a_commit_holds_it_and_none_when_it_does_not(tmp_path, origin):
    # Arrange
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    head = push_change(
        origin,
        "story/4-5-build",
        ".ai-aftifacts/implementation-artifacts/spec-4-5-build.md",
        "---\nstatus: 'in-review'\n---\n",
        tmp_path / "scratch",
    )
    target.fetch(gate, TOKEN)

    # Act
    text = target.file_at(gate, head, ".ai-aftifacts/implementation-artifacts/spec-4-5-build.md")
    missing = target.file_at(gate, head, ".ai-aftifacts/implementation-artifacts/spec-gone.md")

    # Assert
    assert text == "---\nstatus: 'in-review'\n---\n"
    assert missing is None


def test_should_answer_every_path_the_commit_holds_when_the_tree_is_read(tmp_path, origin):
    # Arrange
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    head = push_change(
        origin,
        "story/4-5-build",
        ".ai-aftifacts/implementation-artifacts/spec-4-5-build.md",
        "---\nstatus: 'in-review'\n---\n",
        tmp_path / "scratch",
    )
    target.fetch(gate, TOKEN)

    # Act
    paths = target.ls_tree(gate, head)

    # Assert
    assert ".ai-aftifacts/implementation-artifacts/spec-4-5-build.md" in paths
    assert all(not path.startswith("./") for path in paths)


def test_should_answer_the_raw_name_when_a_tree_holds_a_non_ascii_path(tmp_path, origin):
    # Arrange
    name = "docs/café.md"
    push_change(origin, "main", name, "text\n", tmp_path / "non-ascii-commit")
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    target.fetch(gate, TOKEN)

    # Act
    paths = target.ls_tree(gate, "origin/main")

    # Assert
    assert name in paths


def test_should_name_both_paths_when_a_product_file_moved_into_a_factory_folder(tmp_path, origin):
    # Arrange
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    base = push_change(origin, "main", "src/login.py", "one\ntwo\nthree\n", tmp_path / "first")
    scratch = tmp_path / "second"
    run_git("clone", "--quiet", str(origin), str(scratch))
    (scratch / ".claude").mkdir()
    run_git("mv", "src/login.py", ".claude/login.py", cwd=scratch)
    run_git("commit", "--quiet", "-m", "move the file", cwd=scratch)
    run_git("push", "--quiet", "origin", "main", cwd=scratch)
    target.fetch(gate, TOKEN)

    # Act
    text = target.diff(gate, base, "origin/main")

    # Assert
    assert [path for path, _ in changes(text)] == [".claude/login.py", "src/login.py"]


def test_should_answer_the_added_and_removed_lines_when_the_diff_is_read(tmp_path, origin):
    # Arrange
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    head = push_change(origin, "plan/epic-3", "README.md", "other\n", tmp_path / "scratch")
    target.fetch(gate, TOKEN)

    # Act
    text = target.diff(gate, "origin/main", head)

    # Assert
    assert "-product" in text
    assert "+other" in text


def test_should_answer_no_branch_point_when_the_histories_are_unrelated(tmp_path, origin):
    # Arrange
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    other = tmp_path / "other"
    run_git("init", "--quiet", "--initial-branch=plan", str(other))
    (other / "plan.md").write_text("plan\n")
    run_git("add", "plan.md", cwd=other)
    run_git("commit", "--quiet", "-m", "unrelated", cwd=other)
    run_git("push", "--quiet", str(origin), "plan", cwd=other)
    target.fetch(gate, TOKEN)

    # Act
    branch_point = target.merge_base(gate, "origin/main", "plan")

    # Assert
    assert branch_point is None


def test_should_name_the_branch_when_the_worktree_is_on_one(tmp_path, origin):
    # Arrange
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    target.worktree_add(gate, gate / "story", "story/4-3-dispatch", "origin/main")

    # Act
    branch = target.current_branch(gate / "story")

    # Assert
    assert branch == "story/4-3-dispatch"


def test_should_answer_no_branch_when_the_worktree_is_detached(tmp_path, origin):
    # Arrange
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    target.worktree_add_detached(gate, gate / "validator", "origin/main")

    # Act
    branch = target.current_branch(gate / "validator")

    # Assert
    assert branch is None


def test_should_answer_no_branch_when_the_folder_is_not_a_git_worktree(tmp_path):
    # Arrange
    target = GitCliApi()
    folder = tmp_path / "plain"
    folder.mkdir()

    # Act
    branch = target.current_branch(folder)

    # Assert
    assert branch is None


def test_should_keep_the_history_and_uncommitted_files_when_a_detached_worktree_moves(tmp_path, origin):
    # Arrange
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    left = gate / "story"
    target.worktree_add_detached(gate, left, "origin/main")
    (left / "built.txt").write_text("done\n")
    run_git("add", "built.txt", cwd=left)
    run_git("commit", "--quiet", "-m", "detached work", cwd=left)
    (left / "uncommitted.txt").write_text("still work\n")
    trash = tmp_path / "trash" / "story-4-3"
    trash.parent.mkdir(parents=True)
    target.branch_create(gate, "trash/story-4-3", target.ref_sha(left, "HEAD"))

    # Act
    target.worktree_move(gate, left, trash)
    target.worktree_detach(trash)
    status_after_move = run_git("status", "--porcelain", cwd=trash).strip()
    (trash / ".git").unlink()
    target.worktree_prune(gate)

    # Assert
    assert (trash / "uncommitted.txt").read_text() == "still work\n"
    assert status_after_move == "?? uncommitted.txt"
    assert run_git("log", "--format=%s", "-1", "trash/story-4-3", cwd=gate).strip() == "detached work"
    assert str(trash) not in run_git("worktree", "list", "--porcelain", cwd=gate)
    target.worktree_add_detached(gate, gate / "again", "origin/main")
    assert (gate / "again" / "README.md").read_text() == "product\n"


def test_should_answer_the_source_and_destination_when_a_commit_renames_a_file(tmp_path, origin):
    # Arrange
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    scratch = tmp_path / "rename-scratch"
    push_change(origin, "main", "src/payments.py", "PAY = True\n", tmp_path / "seed-main")
    run_git("clone", "--quiet", str(origin), str(scratch))
    run_git("checkout", "--quiet", "-b", "story/5-6-rename", "origin/main", cwd=scratch)
    run_git("mv", "src/payments.py", "src/refund.py", cwd=scratch)
    run_git("commit", "--quiet", "-m", "rename payments", cwd=scratch)
    run_git("push", "--quiet", "origin", "story/5-6-rename", cwd=scratch)
    head = run_git("rev-parse", "HEAD", cwd=scratch).strip()
    target.fetch(gate, TOKEN)

    # Act
    paths = target.changed_paths(gate, "origin/main", head)

    # Assert
    assert paths == ("src/payments.py", "src/refund.py")


def test_should_remove_the_folder_and_the_admin_entry_when_worktree_remove_runs(tmp_path, origin):
    # Arrange
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    story = gate / "story-5-7"
    target.worktree_add_detached(gate, story, "origin/main")

    # Act
    target.worktree_remove(story)

    # Assert
    assert story.exists() is False
    assert str(story) not in run_git("worktree", "list", "--porcelain", cwd=gate)


def test_should_remove_a_dirty_worktree_when_worktree_remove_runs(tmp_path, origin):
    # Arrange
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    story = gate / "story-5-7"
    target.worktree_add_detached(gate, story, "origin/main")
    (story / "half-written.py").write_text("HALF = True\n")

    # Act
    target.worktree_remove(story)

    # Assert
    assert story.exists() is False
    assert str(story) not in run_git("worktree", "list", "--porcelain", cwd=gate)


def test_should_name_the_ignored_paths_when_worktree_ignored_runs(tmp_path, origin):
    # Arrange
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    story = gate / "story-5-7"
    target.worktree_add_detached(gate, story, "origin/main")
    target.exclude(gate, "ignored.tmp")
    (story / "ignored.tmp").write_text("IGNORED = True\n")
    (story / "tracked.txt").write_text("TRACKED = True\n")

    # Act
    answer = target.worktree_ignored(story)

    # Assert
    assert answer == ("ignored.tmp",)


def test_should_write_the_trailer_when_commit_all_is_given_one(tmp_path, origin):
    # Arrange
    gate = tmp_path / "gate"
    target = GitCliApi()
    target.clone(str(origin), gate, TOKEN)
    target.worktree_add_detached(gate, gate / "story", "origin/main")
    story = gate / "story"
    (story / "status.txt").write_text("done\n")

    # Act
    commit = target.commit_all(story, "5-7: done", AUTHOR, (("Factory-Agent", "runner"),))

    # Assert
    assert run_git("show", "--format=%B", "-s", commit, cwd=story).strip().endswith("Factory-Agent: runner")
