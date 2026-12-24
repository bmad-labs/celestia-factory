from datetime import UTC, datetime, timedelta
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
        self.tried = []
        self.good_ = self.returned_ = None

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

    def try_out(self, sha, export, check):
        self.tried.append(sha)
        export(self.archive)
        check(Path(f"/tmp/{sha}"))

    def use(self, sha):
        self.deployed_ = RuntimeDeploy(sha, "e" * 64, NOW, Path(f"/runtime/{sha}"))
        return self.deployed_

    def good(self):
        return self.good_

    def returned(self):
        return self.returned_

    def clear_returned(self):
        self.returned_ = None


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


def _old_deploy(age):
    return RuntimeDeploy(OTHER, "e" * 64, NOW - age, Path(f"/runtime/{OTHER}"))


def _trees(old="1" * 40, new="1" * 40):
    return {SPEC: SHA, f"{OTHER}:config": old, f"{SHA}:config": new}


@pytest.mark.parametrize(
    ("minutes", "trees", "installs"),
    [
        (59, _trees(), []),
        (60, _trees(), [SHA]),
        (1, _trees(new="2" * 40), [SHA]),
        (1, {SPEC: SHA}, [SHA]),
    ],
    ids=["too young", "one hour old", "a changed setting", "a tree git does not know"],
)
def test_should_wait_one_hour_between_deploys_unless_a_setting_changed(minutes, trees, installs):
    # Arrange
    runtime = FakeRuntime(_old_deploy(timedelta(minutes=minutes)), "e" * 64)
    target = _deploy(git=FakeGit(repositories={GATE}, trees=trees), runtime=runtime)

    # Act
    target.execute()

    # Assert
    assert [sha for sha, _, _ in runtime.installs] == installs


def test_should_deploy_at_once_when_the_user_starts_the_factory():
    # Arrange
    runtime = FakeRuntime(_old_deploy(timedelta(minutes=1)), "e" * 64)
    target = _deploy(git=FakeGit(repositories={GATE}, trees=_trees()), runtime=runtime)

    # Act
    result = target.execute_for_start()

    # Assert
    assert result.sha == SHA


def test_should_make_the_last_good_tree_the_deploy_when_main_still_holds_the_returned_one():
    # Arrange
    runtime, shims = FakeRuntime(RuntimeDeploy(SHA, "e" * 64, NOW, Path(f"/runtime/{SHA}"))), FakeShims()
    runtime.good_, runtime.returned_ = OTHER, SHA
    target = _deploy(runtime=runtime, shims=shims)

    # Act
    result = target.execute()

    # Assert
    assert (result.sha, runtime.installs, runtime.returned_) == (OTHER, [], SHA)
    assert set(shims.roots) == {Path(f"/runtime/{OTHER}")}


def test_should_deploy_the_repair_at_once_and_end_the_return_when_main_moves_on():
    # Arrange
    runtime = FakeRuntime(_old_deploy(timedelta(minutes=1)), "e" * 64)
    runtime.good_, runtime.returned_ = OTHER, "d" * 40
    target = _deploy(git=FakeGit(repositories={GATE}, trees=_trees()), runtime=runtime)

    # Act
    result = target.execute()

    # Assert
    assert (result.sha, runtime.returned_) == (SHA, None)


def test_should_end_the_return_when_main_is_back_at_the_good_tree():
    # Arrange
    runtime = FakeRuntime(RuntimeDeploy(SHA, "e" * 64, NOW, Path(f"/runtime/{SHA}")), "e" * 64)
    runtime.good_, runtime.returned_ = SHA, OTHER
    target = _deploy(runtime=runtime)

    # Act
    target.execute()

    # Assert
    assert (runtime.installs, runtime.returned_) == ([], None)


def test_should_check_the_runtime_of_a_head_and_deploy_nothing_when_it_is_tried_out():
    # Arrange
    runtime, checked = FakeRuntime(), []
    git = FakeGit(repositories={GATE}, trees={"abc:.factory-runtime": SHA})
    target = _deploy(git=git, runtime=runtime, check=checked.append)

    # Act
    target.try_out("abc")

    # Assert
    assert (runtime.tried, runtime.installs, checked) == ([SHA], [], [Path(f"/tmp/{SHA}")])


def test_should_refuse_a_head_that_holds_no_runtime_when_it_is_tried_out():
    # Arrange
    target = _deploy(git=FakeGit(repositories={GATE}, trees={}))

    # Act
    act = lambda: target.try_out("abc")

    # Assert
    with pytest.raises(FactoryError, match="holds no .factory-runtime"):
        act()


class OfflineGit(FakeGit):
    def fetch(self, *arguments):
        raise FactoryError(ErrorCode.UNKNOWN, "no network")


def test_should_leave_the_returned_tree_before_the_fetch_when_github_does_not_answer():
    # Arrange
    runtime = FakeRuntime(RuntimeDeploy(SHA, "e" * 64, NOW, Path(f"/runtime/{SHA}")))
    runtime.good_, runtime.returned_ = OTHER, SHA
    target = _deploy(git=OfflineGit(repositories={GATE}, trees={SPEC: SHA}), runtime=runtime)

    # Act
    act = target.execute

    # Assert
    with pytest.raises(FactoryError, match="no network"):
        act()
    assert (runtime.deployed_.sha, target.reads_main) == (OTHER, False)


def test_should_leave_the_returned_tree_when_the_repair_on_main_does_not_start():
    # Arrange
    failed = FactoryError(ErrorCode.UNKNOWN, "the new Factory runtime does not start")
    runtime = FakeRuntime(RuntimeDeploy(OTHER, "e" * 64, NOW, Path(f"/runtime/{OTHER}")), error=failed)
    runtime.good_, runtime.returned_ = "a" * 40, OTHER
    target = _deploy(runtime=runtime)

    # Act
    result = target.execute()

    # Assert
    assert (result.sha, runtime.returned_, target.reads_main) == ("a" * 40, OTHER, True)
