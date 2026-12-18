from datetime import UTC, datetime
from pathlib import Path

import pytest

from celestia.modules.control.usecases.deploy_runtime_usecase import (
    RUNTIME_PROBLEM,
    DeployRuntimeUseCase,
)
from celestia.modules.control.usecases.fakes import FakeHealth, FakeSnapshots
from celestia.modules.delivery.commands.handlers.sync_staging_handler import SyncStagingHandler
from celestia.modules.delivery.commands.sync_staging_command import SyncStagingCommand
from celestia.modules.delivery.usecases.fakes import FakeRecords
from celestia.modules.publishing.usecases.fakes import FakeAppToken, FakeGit
from celestia.shared.api.impl.git_cli_api import GitCliApi
from celestia.shared.api.impl.git_test_repos import make_origin, push_change, run_git
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.pyyaml_parser import PyYamlParser
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.constants.branches import MERGE_WORKTREE
from celestia.shared.domain.entities.runtime_deploy import RuntimeDeploy
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.files.repositories.yaml_plan_repository import YamlPlanRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
SHA = "b7e2c9d0a1f2e3d4c5b6a7980f1e2d3c4b5a6978"
OTHER = "f" * 40
GATE = Path("/home/gate")
SPEC = "refs/remotes/origin/main:.factory-runtime"
MAIN = "refs/remotes/origin/main"


class FakeRuntime:
    """The deploy the runner records: `deployed` is what it answers, `digest_on_disk` what a loop finds."""

    def __init__(self, deployed=None, digest_on_disk=None, error: Exception | None = None, archive=None):
        self.deployed_ = deployed
        self.archive = archive or Path("/tmp/runtime.tar")
        self.digest_on_disk = digest_on_disk
        self.error = error
        self.installs = []

    def deployed(self):
        return self.deployed_

    def install(self, sha, export, check, running_sha=None, keep=()):
        self.installs.append((sha, running_sha, tuple(keep) if keep is not None else None))
        if self.error is not None:
            raise self.error
        export(self.archive)
        check(Path(f"/tmp/{sha}"))
        self.deployed_ = RuntimeDeploy(sha, "e" * 64, NOW, Path(f"/runtime/{sha}"))
        self.digest_on_disk = "e" * 64
        return self.deployed_

    def digest(self, sha):
        return self.digest_on_disk if self.deployed_ is not None and self.deployed_.sha == sha else None


class FakeShims:
    def __init__(self):
        self.roots = []

    def install(self, runtime_root):
        self.roots.append(runtime_root)


def _deploy(
    git=None, runtime=None, shims=None, health=None, check=None, keep_shas=None, main_branch=None, gate=GATE
):
    return DeployRuntimeUseCase(
        git or FakeGit(repositories={GATE}, trees={SPEC: SHA}),
        FakeAppToken(),
        runtime or FakeRuntime(),
        shims or FakeShims(),
        health or FakeHealth(),
        gate,
        check or (lambda folder: None),
        keep_shas=keep_shas or (lambda: ()),
        now=lambda: NOW,
        main_branch=main_branch or MainBranch(),
    )


def test_should_copy_the_tree_record_it_and_point_the_shims_when_main_holds_a_new_runtime():
    # Arrange
    runtime, shims = FakeRuntime(), FakeShims()
    git = FakeGit(repositories={GATE}, trees={SPEC: SHA})
    target = _deploy(git=git, runtime=runtime, shims=shims)

    # Act
    result = target.execute()

    # Assert
    assert (result.sha, runtime.installs) == (SHA, [(SHA, None, ())])
    assert shims.roots == [Path(f"/runtime/{SHA}")]
    assert ("fetch", GATE, "token1") in git.calls


def test_should_copy_nothing_rewrite_the_shims_and_close_the_problem_when_the_deploy_is_current():
    # Arrange
    deployed = RuntimeDeploy(SHA, "e" * 64, NOW, Path(f"/runtime/{SHA}"))
    runtime, shims, health = FakeRuntime(deployed, "e" * 64), FakeShims(), FakeHealth()
    health.add(RUNTIME_PROBLEM, "an older failure", NOW)
    target = _deploy(runtime=runtime, shims=shims, health=health)

    # Act
    result = target.execute()

    # Assert
    assert result == deployed
    assert runtime.installs == []
    assert shims.roots == [deployed.root]
    assert health.open == {}


def test_should_redeploy_the_same_sha_when_the_tree_on_disk_no_longer_matches_its_record():
    # Arrange
    deployed = RuntimeDeploy(SHA, "e" * 64, NOW, Path(f"/runtime/{SHA}"))
    runtime = FakeRuntime(deployed, "0" * 64)
    target = _deploy(runtime=runtime)

    # Act
    result = target.execute()

    # Assert
    assert (runtime.installs, result.sha) == ([(SHA, None, ())], SHA)


def test_should_open_no_problem_and_deploy_nothing_when_no_gate_clone_exists_yet():
    # Arrange
    runtime = FakeRuntime()
    target = _deploy(git=FakeGit(), runtime=runtime)

    # Act
    result = target.execute()

    # Assert
    assert (result, runtime.installs) == (None, [])


@pytest.mark.parametrize("loops", [1, 2])
def test_should_keep_the_old_runtime_and_open_no_problem_before_three_failed_loops(loops):
    # Arrange
    old = RuntimeDeploy(OTHER, "e" * 64, NOW, Path(f"/runtime/{OTHER}"))
    runtime = FakeRuntime(old, error=FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "no answer"))
    health = FakeHealth()
    target = _deploy(runtime=runtime, health=health)

    # Act
    results = [target.execute() for _ in range(loops)]

    # Assert
    assert results == [old] * loops
    assert health.open == {}


def test_should_open_the_runtime_problem_when_the_deploy_fails_three_loops_in_a_row():
    # Arrange
    old = RuntimeDeploy(OTHER, "e" * 64, NOW, Path(f"/runtime/{OTHER}"))
    runtime = FakeRuntime(old, error=FactoryError(ErrorCode.GITHUB_UNAVAILABLE, "no answer"))
    health = FakeHealth()
    target = _deploy(runtime=runtime, health=health)

    # Act
    results = [target.execute() for _ in range(3)]

    # Assert
    assert results == [old] * 3
    [problem] = health.problems()
    assert (problem.key, "CF501" in problem.message, "no answer" in problem.message) == (
        RUNTIME_PROBLEM,
        True,
        True,
    )


def test_should_refuse_the_copy_when_the_deployed_config_does_not_load():
    # Arrange
    runtime = FakeRuntime()

    def refuse(folder):
        raise FactoryError(ErrorCode.CONFIG_INVALID, "config/factory.toml: budget is missing")

    health = FakeHealth()
    target = _deploy(runtime=runtime, health=health, check=refuse)

    # Act
    result = target.execute()

    # Assert
    assert (result, runtime.deployed_) == (None, None)
    assert health.open == {}


def test_should_open_the_runtime_problem_when_main_holds_no_runtime():
    # Arrange
    health = FakeHealth()
    target = _deploy(git=FakeGit(repositories={GATE}, refs={MAIN: SHA}), health=health)

    # Act
    result = target.execute()

    # Assert
    assert result is None
    [problem] = health.problems()
    assert problem.key == RUNTIME_PROBLEM
    assert ".factory-runtime" in problem.message


def test_should_keep_every_tree_a_session_still_runs_when_a_new_runtime_installs():
    # Arrange
    runtime = FakeRuntime()
    target = _deploy(runtime=runtime, keep_shas=lambda: ("1" * 40, "2" * 40))

    # Act
    target.execute()

    # Assert
    assert runtime.installs == [(SHA, None, ("1" * 40, "2" * 40))]


def test_should_fail_closed_and_prune_nothing_when_the_registry_does_not_read():
    # Arrange
    runtime = FakeRuntime()

    def refuse():
        raise FactoryError(ErrorCode.UNKNOWN, "sessions.json did not read")

    target = _deploy(runtime=runtime, keep_shas=refuse)

    # Act
    target.execute()

    # Assert
    assert runtime.installs == [(SHA, None, None)]


def test_should_refuse_with_cf604_when_a_start_finds_no_runtime_to_launch():
    # Arrange
    target = _deploy(git=FakeGit(repositories={GATE}, refs={MAIN: SHA}))

    # Act
    act = lambda: target.execute_for_start()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.CONFIG_MISSING


def test_should_answer_the_deploy_a_start_can_launch_from_when_main_holds_one():
    # Arrange
    target = _deploy()

    # Act
    result = target.execute_for_start()

    # Assert
    assert result.sha == SHA


def test_should_deploy_from_the_configured_branch_when_main_branch_names_another_branch():
    # Arrange
    runtime = FakeRuntime()
    git = FakeGit(
        repositories={GATE}, trees={SPEC: OTHER, "refs/remotes/origin/idea/x:.factory-runtime": SHA}
    )
    target = _deploy(git=git, runtime=runtime, main_branch=MainBranch("idea/x"))

    # Act
    result = target.execute()

    # Assert
    assert (result.sha, runtime.installs) == (SHA, [(SHA, None, ())])


def test_should_refuse_with_cf604_naming_the_configured_branch_when_it_holds_no_runtime():
    # Arrange
    git = FakeGit(repositories={GATE}, trees={SPEC: SHA})
    target = _deploy(git=git, main_branch=MainBranch("idea/x"))

    # Act
    act = lambda: target.execute_for_start()

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.CONFIG_MISSING
    assert raised.value.message == (
        "no .factory-runtime/ is deployed from origin/idea/x; commit the installed Factory to origin/idea/x "
        "and start again"
    )


def test_should_deploy_and_cut_staging_from_the_configured_branch_and_leave_main_when_both_run(tmp_path):
    # Arrange
    origin = make_origin(tmp_path)
    push_change(origin, "main", ".factory-runtime/VERSION", "main\n", tmp_path / "main")
    idea = push_change(origin, "idea/x", ".factory-runtime/VERSION", "idea\n", tmp_path / "idea")
    main_before = run_git("rev-parse", "main", cwd=origin).strip()
    main_branch = MainBranch("idea/x")
    gate = tmp_path / "gate"
    sync = SyncStagingHandler(
        GitCliApi(),
        FakeAppToken(),
        str(origin),
        gate,
        FakeRecords(),
        FakeSnapshots(),
        FakeHealth(),
        CommandBus(),
        YamlPlanRepository(gate / MERGE_WORKTREE, PyYamlParser(), JsonschemaValidator()),
        main_branch=main_branch,
    )
    runtime = FakeRuntime(archive=tmp_path / "runtime.tar")
    target = _deploy(git=GitCliApi(), runtime=runtime, main_branch=main_branch, gate=gate)

    # Act
    sync.execute(SyncStagingCommand())
    deployed = target.execute()

    # Assert
    assert deployed.sha == run_git("rev-parse", "idea/x:.factory-runtime", cwd=origin).strip()
    assert run_git("rev-parse", "staging", cwd=origin).strip() == idea
    assert run_git("rev-parse", "main", cwd=origin).strip() == main_before
