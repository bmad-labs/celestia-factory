import json
import logging
import os
import shutil
import stat
import uuid
from datetime import UTC, datetime
from pathlib import Path

import pytest

from celestia.modules.auth.commands.require_login_command import RequireLoginCommand
from celestia.modules.control.models.requests.start_factory_request import StartFactoryRequest
from celestia.modules.control.usecases.fakes import (
    FakeBlueprints,
    FakeBus,
    FakeClaude,
    FakeClaudeConfig,
    FakeConfig,
    FakeDeployRuntime,
    FakeLoadAppEnv,
    FakeLocks,
    FakePermissions,
    FakePower,
    FakePrepareClaudeCode,
    FakeRegistry,
    FakeSkills,
)
from celestia.modules.control.usecases.start_factory_usecase import StartFactoryUseCase
from celestia.modules.delivery.commands.grade_readiness_command import GradeReadinessCommand
from celestia.modules.delivery.commands.handlers.grade_readiness_handler import GradeReadinessHandler
from celestia.modules.delivery.commands.handlers.sync_staging_handler import SyncStagingHandler
from celestia.modules.delivery.commands.sync_staging_command import SyncStagingCommand
from celestia.modules.delivery.usecases.grade_readiness_usecase import GradeReadinessUseCase
from celestia.modules.github_writes.usecases.fakes import FakeGitHub
from celestia.modules.publishing.usecases.fakes import FakeAppToken, FakeGit
from celestia.modules.sessions.commands.launch_session_command import LaunchSessionCommand
from celestia.modules.sessions.usecases.fakes import FakeRecords, FakeStops
from celestia.modules.talk.commands.ensure_general_channel_command import EnsureGeneralChannelCommand
from celestia.modules.talk.commands.ensure_interviews_channel_command import (
    EnsureInterviewsChannelCommand,
)
from celestia.modules.talk.commands.handlers.seed_contacts_handler import SeedContactsHandler
from celestia.modules.talk.commands.seed_contacts_command import SeedContactsCommand
from celestia.modules.talk.usecases.seed_contacts_usecase import SeedContactsUseCase
from celestia.shared.api.impl.git_cli_api import GitCliApi
from celestia.shared.api.impl.git_test_repos import make_origin, push_change, run_git
from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.posix_file_permissions_api import PosixFilePermissionsApi
from celestia.shared.api.impl.pyyaml_parser import PyYamlParser
from celestia.shared.bus.command_bus import CommandBus
from celestia.shared.domain.constants.branches import MERGE_WORKTREE
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.entities.shutdown import Shutdown, ShutdownMode
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.merge_record import already_merged_outcome, merge_key
from celestia.shared.domain.rules.record_files import record_source
from celestia.shared.domain.rules.skill_check import ProductSkills, SkillNeed
from celestia.shared.domain.types.agent_status import AgentStatus
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.domain.types.health_problem import HealthProblem
from celestia.shared.domain.types.main_branch import MainBranch
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, BlueprintGlobs, ProductLayout
from celestia.shared.files.repositories.file_blueprint_repository import FileBlueprintRepository
from celestia.shared.files.repositories.file_write_journal import FileWriteJournal
from celestia.shared.files.repositories.json_health_problem_repository import (
    JsonHealthProblemRepository,
)
from celestia.shared.files.repositories.json_snapshot_repository import JsonSnapshotRepository
from celestia.shared.files.repositories.jsonl_record_repository import JsonlRecordRepository
from celestia.shared.files.repositories.yaml_plan_repository import YamlPlanRepository
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

BLUEPRINT = Path("/product/.ai-aftifacts/planning-artifacts")
RELATIVE = Path(".ai-aftifacts/planning-artifacts")
FULL_BLUEPRINT = [
    "intent/intent.md",
    "prds/prd-shop/prd.md",
    "architecture/arch-shop/ARCHITECTURE-SPINE.md",
    "architecture/arch-shop/designs/README.md",
    "specs/spec-shop/SPEC.md",
    "holdouts/checkout.md",
]
URL = "https://github.com/acme/shop.git"
HOME = FactoryHome(Path("/home/.celestia/acme-shop"))
WORK = HOME.work
ROLES = ["po", "architect", "delivery-manager", "review-lead", "operations-director"]


class FakeHealth:
    """The open problems by key, as `registry/health.json` holds them."""

    def __init__(self, problems=()):
        self.open = {problem.key: problem for problem in problems}

    def problems(self):
        return list(self.open.values())

    def add(self, key, message, now):
        self.open[key] = HealthProblem(key, message, now)

    def remove(self, key):
        self.open.pop(key, None)


def _request(blueprint=BLUEPRINT, relative=RELATIVE) -> StartFactoryRequest:
    return StartFactoryRequest(blueprint, relative)


def _target(
    config,
    blueprint=FULL_BLUEPRINT,
    staging_blueprint=None,
    claude=None,
    git=None,
    bus=None,
    config_error=None,
    permissions=None,
    registry=None,
    locks=None,
    claude_config=None,
    deploy=None,
    power=None,
    stops=None,
    records=None,
    health=None,
    prepare_claude_code=None,
    github=None,
    load_app_env=None,
    home=None,
    skills=None,
    blueprints=None,
    layout=DEFAULT_LAYOUT,
):
    home = home or HOME
    staged = list(blueprint) if staging_blueprint is None else list(staging_blueprint)
    return StartFactoryUseCase(
        blueprints or FakeBlueprints({BLUEPRINT: list(blueprint), home.work / "staging" / RELATIVE: staged}),
        FakeConfig(config, config_error),
        claude or FakeClaude(),
        bus or FakeBus(),
        git or FakeGit(),
        permissions or FakePermissions(),
        FakeAppToken(),
        github or FakeGitHub(),
        URL,
        home,
        health or FakeHealth(),
        registry or FakeRegistry(),
        locks or FakeLocks(),
        claude_config or FakeClaudeConfig(),
        deploy or FakeDeployRuntime(),
        prepare_claude_code or FakePrepareClaudeCode(error=config_error),
        load_app_env or FakeLoadAppEnv(),
        power or FakePower(),
        stops or FakeStops(),
        records or FakeRecords(),
        skills or FakeSkills(),
        layout=layout,
    )


def _launch(role: str, resume_session_id: str | None = None) -> LaunchSessionCommand:
    return LaunchSessionCommand(
        agent_id=role,
        role=Role(role),
        cwd=WORK / role,
        first_prompt=f"Load the factory-{role} skill and follow its boot read order.",
        resume_session_id=resume_session_id,
    )


def _refusal(target, blueprint=BLUEPRINT) -> FactoryError:
    with pytest.raises(FactoryError) as raised:
        target.execute(_request(blueprint))
    return raised.value


def test_should_sync_staging_then_add_staging_and_role_worktrees_when_every_check_passes(config):
    # Arrange
    mock_git = FakeGit()
    mock_bus = FakeBus()
    mock_permissions = FakePermissions()
    target = _target(config, git=mock_git, bus=mock_bus, permissions=mock_permissions)

    # Act
    result = target.execute(_request())

    # Assert
    assert result.summary == (
        f"Started on {BLUEPRINT}. Agents running: po, architect, delivery-manager, review-lead, "
        "operations-director. Skills: factory-po: bmad-spec ok. No health problem."
    )
    assert mock_bus.commands == [
        RequireLoginCommand(),
        SyncStagingCommand(),
        GradeReadinessCommand("start", RELATIVE),
        EnsureGeneralChannelCommand(),
        EnsureInterviewsChannelCommand(),
        SeedContactsCommand(),
        *[_launch(role) for role in ROLES],
    ]
    assert mock_git.calls == [
        ("clone_local", HOME.gate, WORK, URL),
        ("fetch", WORK, "token1"),
        ("worktree_prune", WORK),
        ("worktree_add_detached", WORK, WORK / "staging", "origin/staging"),
        *[("worktree_add_detached", WORK, WORK / role, "origin/staging") for role in ROLES],
    ]
    assert mock_permissions.changes == [(WORK / "staging", True)]


def test_should_refuse_before_any_agent_launches_when_a_skill_is_missing(config):
    # Arrange
    need = SkillNeed("factory-dev", "bmad-build-auto", "bmad-build")
    skills = FakeSkills(ProductSkills(("factory-dev",), (need,)))
    mock_bus = FakeBus()
    target = _target(config, bus=mock_bus, skills=skills)

    # Act
    act = lambda: target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code is ErrorCode.SKILL_MISSING
    assert "bmad-build-auto" in refused.value.message
    assert "bmad-build" in refused.value.message
    assert "npx bmad-method@6.12.4 install" in refused.value.message
    assert "commit and push the skills to origin/staging" in refused.value.message
    assert str(Path("/product")) in refused.value.message
    assert str(HOME.work / "staging") not in refused.value.message
    assert [command for command in mock_bus.commands if isinstance(command, LaunchSessionCommand)] == []
    assert skills.products == [HOME.work / "staging"]


def test_should_read_the_staging_tree_when_the_checkout_holds_the_skill_only(config):
    # Arrange
    need = SkillNeed("factory-dev", "bmad-build-auto", "bmad-build")
    checkout = Path("/product")
    staging = HOME.work / "staging"
    skills = FakeSkills(
        found=ProductSkills((), ()),
        found_by_product={checkout: ProductSkills(("factory-dev",), (need,))},
    )
    target = _target(config, skills=skills)

    # Act
    act = lambda: target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code is ErrorCode.SKILL_MISSING
    assert "commit and push" in refused.value.message
    assert "origin/staging" in refused.value.message
    assert str(checkout) in refused.value.message
    assert str(staging) not in refused.value.message
    assert "npx celestia-factory install" not in refused.value.message
    assert skills.products == [staging, checkout]


def test_should_refuse_when_the_role_skills_declare_nothing(config):
    # Arrange
    skills = FakeSkills(ProductSkills(("factory-dev", "factory-po"), ()))
    mock_bus = FakeBus()
    target = _target(config, bus=mock_bus, skills=skills)

    # Act
    act = lambda: target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code is ErrorCode.SKILL_MISSING
    assert "requires-skills" in refused.value.message
    assert "npx celestia-factory install" in refused.value.message
    assert str(HOME.work / "staging") not in refused.value.message
    assert [command for command in mock_bus.commands if isinstance(command, LaunchSessionCommand)] == []


def test_should_refuse_when_a_role_skill_cannot_be_read(config):
    # Arrange
    skills = FakeSkills(error=OSError("factory-dev/SKILL.md is a directory"))
    target = _target(config, skills=skills)

    # Act
    act = lambda: target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code is ErrorCode.SKILL_MISSING
    assert "do not read" in refused.value.message


def test_should_use_the_repo_root_as_the_product_root_when_the_blueprint_is_it(config):
    # Arrange
    target = _target(config)
    request = StartFactoryRequest(Path("/product"), Path("."))

    # Act
    root = target._product_root(request)

    # Assert
    assert root == Path("/product")


def test_should_refuse_when_a_role_worktree_lacks_a_staged_skill(config):
    # Arrange
    need = SkillNeed("factory-po", "bmad-spec", None)
    skills = FakeSkills(
        ProductSkills(("factory-po",), (need,)),
        present=("bmad-spec",),
        present_by_product={HOME.work / "po": set()},
    )
    target = _target(config, skills=skills)

    # Act
    act = lambda: target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code is ErrorCode.SKILL_MISSING
    assert str(HOME.work / "po") in refused.value.message
    assert "push or discard" in refused.value.message


def test_should_name_the_skill_lines_in_the_summary_when_a_fallback_satisfies_the_need(config):
    # Arrange
    need = SkillNeed("factory-dev", "bmad-build-auto", "bmad-build")
    skills = FakeSkills(ProductSkills(("factory-dev",), (need,)), present=("bmad-build",))
    target = _target(config, skills=skills)

    # Act
    result = target.execute(_request())

    # Assert
    assert "factory-dev: bmad-build-auto (fallback bmad-build) ok" in result.summary


def test_should_seed_the_contacts_before_the_first_launch_when_the_factory_starts(config):
    # Arrange
    mock_bus = FakeBus()
    target = _target(config, bus=mock_bus)

    # Act
    target.execute(_request())

    # Assert
    seeded = mock_bus.commands.index(SeedContactsCommand())
    assert mock_bus.commands.count(SeedContactsCommand()) == 1
    assert mock_bus.commands.index(EnsureInterviewsChannelCommand()) < seeded
    assert seeded < mock_bus.commands.index(_launch(ROLES[0]))


def test_should_create_the_three_factory_labels_when_every_check_passes(config):
    # Arrange
    github = FakeGitHub()
    target = _target(config, github=github)

    # Act
    target.execute(_request())

    # Assert
    assert github.created_labels == ["factory:story", "factory:escalation", "factory:release"]


def test_should_start_anyway_and_log_it_when_a_label_cannot_be_created(config, caplog):
    # Arrange
    github = FakeGitHub(
        label_error=FactoryError(
            ErrorCode.GITHUB_REJECTED, "HTTP 403: Resource not accessible by integration"
        )
    )
    target = _target(config, github=github)

    # Act
    with caplog.at_level(logging.WARNING):
        result = target.execute(_request())

    # Assert
    assert result.summary.startswith(f"Started on {BLUEPRINT}. Agents running: po,")
    assert "the label factory:story was not created" in caplog.text


def test_should_load_the_app_environment_before_the_shared_agents_when_every_check_passes(config):
    # Arrange
    mock_bus = FakeBus()

    class RecordingLoader(FakeLoadAppEnv):
        def execute(self):
            mock_bus.commands.append("app-env")
            super().execute()

    load_app_env = RecordingLoader()
    target = _target(config, bus=mock_bus, load_app_env=load_app_env)

    # Act
    target.execute(_request())

    # Assert
    assert (load_app_env.calls, mock_bus.commands.index("app-env")) == (1, 3)
    assert mock_bus.commands.index("app-env") < mock_bus.commands.index(_launch(ROLES[0]))


def test_should_refuse_cf604_and_launch_nothing_when_the_app_secrets_cannot_be_loaded(config):
    # Arrange
    mock_bus = FakeBus()
    load_app_env = FakeLoadAppEnv(
        error=FactoryError(ErrorCode.CONFIG_MISSING, "keychain item DATABASE_URL is missing")
    )
    target = _target(config, bus=mock_bus, load_app_env=load_app_env)

    # Act
    act = lambda: target.execute(_request())

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert (refused.value.error_code, mock_bus.commands) == (
        ErrorCode.CONFIG_MISSING,
        [RequireLoginCommand(), SyncStagingCommand(), GradeReadinessCommand("start", RELATIVE)],
    )
    assert [command for command in mock_bus.commands if isinstance(command, LaunchSessionCommand)] == []


def test_should_hold_the_mac_awake_with_the_runner_pid_when_every_check_passes(config):
    # Arrange
    power = FakePower()
    target = _target(config, power=power)

    # Act
    target.execute(_request())

    # Assert
    assert power.held == [os.getpid()]


def test_should_start_anyway_when_caffeinate_cannot_run(config):
    # Arrange
    power = FakePower(error=FactoryError(ErrorCode.UNKNOWN, "caffeinate did not run"))
    target = _target(config, power=power)

    # Act
    result = target.execute(_request())

    # Assert
    assert result.summary.startswith(f"Started on {BLUEPRINT}.")
    assert power.held == []


def test_should_move_staging_and_add_only_missing_role_worktrees_when_the_work_clone_exists(config):
    # Arrange
    mock_git = FakeGit(
        repositories={WORK, WORK / "staging", WORK / "po", WORK / "architect"},
        refs={"HEAD": "sha1", "origin/staging": "sha1"},
    )
    mock_permissions = FakePermissions()
    target = _target(config, git=mock_git, permissions=mock_permissions)

    # Act
    target.execute(_request())

    # Assert
    assert mock_git.calls == [
        ("fetch", WORK, "token1"),
        ("worktree_prune", WORK),
        ("reset_hard", WORK / "staging", "origin/staging"),
        *[("worktree_add_detached", WORK, WORK / role, "origin/staging") for role in ROLES[2:]],
    ]
    assert mock_permissions.changes == [(WORK / "staging", False), (WORK / "staging", True)]


@pytest.mark.parametrize(
    ("absent", "expected"),
    [
        (["intent/"], "has no intent;"),
        (["prds/", "architecture/arch-shop/designs/"], "has no PRD, no technical design;"),
        (["architecture/"], "has no architecture, no technical design;"),
    ],
)
def test_should_refuse_with_cf604_naming_the_parts_and_touch_nothing_when_a_part_is_missing(
    config, absent, expected
):
    # Arrange
    files = [file for file in FULL_BLUEPRINT if not any(file.startswith(prefix) for prefix in absent)]
    mock_git = FakeGit()
    mock_bus = FakeBus()
    target = _target(config, blueprint=files, git=mock_git, bus=mock_bus)

    # Act
    error = _refusal(target)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_MISSING
    assert f"The Blueprint at {BLUEPRINT} {expected} add them and start again" == error.message
    assert mock_git.calls == []
    assert mock_bus.commands == []


def test_should_say_without_them_when_two_optional_parts_are_missing(config):
    # Arrange
    files = [file for file in FULL_BLUEPRINT if not file.startswith(("specs/", "holdouts/"))]
    target = _target(config, blueprint=files)

    # Act
    result = target.execute(_request())

    # Assert
    assert result.state == "running"
    assert result.summary == (
        f"Started on {BLUEPRINT}. Agents running: po, architect, delivery-manager, review-lead, "
        "operations-director. Skills: factory-po: bmad-spec ok. Warning: the Blueprint has no spec and "
        "no Holdout Scenarios; the Factory goes on without them. No health problem."
    )


def test_should_say_without_it_when_one_optional_part_is_missing(config):
    # Arrange
    files = [file for file in FULL_BLUEPRINT if not file.startswith("specs/")]
    target = _target(config, blueprint=files)

    # Act
    result = target.execute(_request())

    # Assert
    assert "has no spec; the Factory goes on without it." in result.summary


def test_should_say_without_them_when_only_the_holdouts_are_missing(config):
    # Arrange
    files = [file for file in FULL_BLUEPRINT if not file.startswith("holdouts/")]
    target = _target(config, blueprint=files)

    # Act
    result = target.execute(_request())

    # Assert
    assert "has no Holdout Scenarios; the Factory goes on without them." in result.summary


def test_should_refuse_with_cf101_when_the_blueprint_is_not_a_folder(config):
    # Arrange
    target = _target(config)

    # Act
    error = _refusal(target, Path("/elsewhere"))

    # Assert
    assert error.error_code is ErrorCode.INPUT_INVALID
    assert error.message == "control.start: /elsewhere is not a folder"


@pytest.mark.parametrize("code", [ErrorCode.CONFIG_MISSING, ErrorCode.CONFIG_INVALID])
def test_should_pass_the_config_refusal_on_and_sync_nothing_when_the_config_is_wrong(config, code):
    # Arrange
    mock_bus = FakeBus()
    config_error = FactoryError(code, "factory.toml: budget_usd_per_day")
    target = _target(config, bus=mock_bus, config_error=config_error)

    # Act
    error = _refusal(target)

    # Assert
    assert error is config_error
    assert mock_bus.commands == []


def test_should_refuse_with_the_smoke_failure_and_launch_nothing_when_the_new_pin_failed(config):
    # Arrange
    mock_bus = FakeBus()
    refusal = FactoryError(ErrorCode.SMOKE_TEST_FAILED, "The Claude Code 2.1.308 smoke test failed")
    target = _target(config, bus=mock_bus, prepare_claude_code=FakePrepareClaudeCode(error=refusal))

    # Act
    error = _refusal(target)

    # Assert
    assert error.error_code is ErrorCode.SMOKE_TEST_FAILED
    assert error.message == "The Claude Code 2.1.308 smoke test failed"
    assert mock_bus.commands == []


def test_should_pass_the_conflict_on_and_build_no_work_clone_when_sync_staging_fails(config):
    # Arrange
    mock_git = FakeGit()
    mock_bus = FakeBus()
    conflict = FactoryError(ErrorCode.STAGING_CONFLICT, "main does not merge into staging")
    mock_bus.failures += [None, conflict]
    target = _target(config, git=mock_git, bus=mock_bus)

    # Act
    error = _refusal(target)

    # Assert
    assert error is conflict
    assert mock_git.calls == []


def _blueprint_folder(root: Path) -> Path:
    for file in FULL_BLUEPRINT:
        (root / file).parent.mkdir(parents=True, exist_ok=True)
        (root / file).write_text("text\n")
    return root


def _push_blueprint(origin: Path, scratch: Path) -> str:
    """Push every part to `main`, so the work clone's `staging` holds what the Agents read."""
    run_git("clone", "--quiet", str(origin), str(scratch))
    _blueprint_folder(scratch / RELATIVE)
    run_git("add", "--all", cwd=scratch)
    run_git("commit", "--quiet", "-m", "blueprint", cwd=scratch)
    run_git("push", "--quiet", "origin", "main", cwd=scratch)
    return run_git("rev-parse", "HEAD", cwd=scratch).strip()


def _real_target(
    config, home: Path, origin: Path, health=None, registry=None, claude=None, skills=None
) -> StartFactoryUseCase:
    git = GitCliApi()
    app_token = FakeAppToken()
    bus = CommandBus()
    journal = FileWriteJournal(home / "registry" / "write-journal.txt")
    snapshots = JsonSnapshotRepository(FactoryHome(home).factory_root, journal)
    handler = SyncStagingHandler(
        git,
        app_token,
        str(origin),
        home / "gate",
        JsonlRecordRepository(FactoryHome(home).factory_root, journal, JsonschemaValidator()),
        snapshots,
        JsonHealthProblemRepository(FactoryHome(home).health_file),
        bus,
        YamlPlanRepository(home / "gate" / MERGE_WORKTREE, PyYamlParser(), JsonschemaValidator()),
        main_branch=MainBranch(),
    )
    bus.register(handler.command_type, handler.execute)
    # The readiness grade reads the tree the sync just pushed, so this start writes a real record.
    grade = GradeReadinessHandler(
        GradeReadinessUseCase(
            JsonlRecordRepository(
                FactoryHome(home).factory_root,
                FileWriteJournal(home / "registry" / "write-journal.txt"),
                JsonschemaValidator(),
            ),
            FileBlueprintRepository(),
            git,
            home / "gate" / MERGE_WORKTREE,
        )
    )
    bus.register(grade.command_type, grade.execute)
    bus.register(RequireLoginCommand, lambda command: None)
    bus.register(LaunchSessionCommand, lambda command: command.agent_id)
    bus.register(EnsureGeneralChannelCommand, lambda command: None)
    bus.register(EnsureInterviewsChannelCommand, lambda command: None)
    seed = SeedContactsHandler(SeedContactsUseCase(snapshots, FakeConfig(config)))
    bus.register(seed.command_type, seed.execute)
    return StartFactoryUseCase(
        FileBlueprintRepository(),
        FakeConfig(config),
        claude or FakeClaude(),
        bus,
        git,
        PosixFilePermissionsApi(),
        app_token,
        FakeGitHub(),
        str(origin),
        FactoryHome(home),
        health or FakeHealth(),
        registry or FakeRegistry(),
        FakeLocks(),
        FakeClaudeConfig(),
        FakeDeployRuntime(),
        FakePrepareClaudeCode(),
        FakeLoadAppEnv(),
        FakePower(),
        FakeStops(),
        JsonlRecordRepository(FactoryHome(home).factory_root, journal, JsonschemaValidator()),
        skills or FakeSkills(),
    )


def _checkout_state(checkout: Path) -> tuple[str, str, str]:
    return (
        run_git("rev-parse", "HEAD", cwd=checkout),
        run_git("for-each-ref", "--format=%(refname) %(objectname)", cwd=checkout),
        run_git("status", "--porcelain", "--untracked-files=all", cwd=checkout),
    )


def test_should_build_the_work_clone_from_origin_and_leave_the_user_checkout_alone_when_started(
    tmp_path, config
):
    # Arrange
    origin = make_origin(tmp_path)
    main = _push_blueprint(origin, tmp_path / "blueprint-seed")
    checkout = tmp_path / "checkout"
    run_git("clone", "--quiet", str(origin), str(checkout))
    blueprint = checkout / RELATIVE
    before = _checkout_state(checkout)
    home = tmp_path / "home"
    target = _real_target(config, home, origin)

    # Act
    target.execute(_request(blueprint))

    # Assert
    work = home / "work"
    assert sorted(path.name for path in work.iterdir()) == sorted([".git", "staging", *ROLES])
    assert run_git("remote", "get-url", "origin", cwd=work).strip() == str(origin)
    staging = run_git("rev-parse", "staging", cwd=origin).strip()
    assert run_git("merge-base", "--is-ancestor", main, staging, cwd=origin) == ""
    for name in ["staging", *ROLES]:
        assert run_git("rev-parse", "HEAD", cwd=work / name).strip() == staging
        assert run_git("branch", "--show-current", cwd=work / name) == ""
    assert _checkout_state(checkout) == before
    assert stat.S_IMODE((work / "staging/README.md").stat().st_mode) & 0o222 == 0
    assert stat.S_IMODE((work / "po/README.md").stat().st_mode) & 0o200


def test_should_record_the_readiness_grade_of_staging_when_a_real_start_runs(tmp_path, config):
    # Arrange
    origin = make_origin(tmp_path)
    _push_blueprint(origin, tmp_path / "blueprint-seed")
    checkout = tmp_path / "checkout"
    run_git("clone", "--quiet", str(origin), str(checkout))
    home = tmp_path / "home"
    target = _real_target(config, home, origin)

    # Act
    target.execute(_request(checkout / RELATIVE))

    # Assert
    log = home / "gate/state/.factory/grades/readiness.jsonl"
    record = json.loads(log.read_text(encoding="utf-8").strip())
    assert record["kind"] == "grade.readiness"
    assert record["trigger"] == "start"
    assert record["sha"] == run_git("rev-parse", "staging", cwd=origin).strip()
    assert record["grade"] == "bronze"
    assert record["failed_checks"] == [
        "gitignore",
        "ci-workflow",
        "pr-template",
        "app-start",
        "ci-green",
        "holdouts-on-staging",
    ]


def test_should_move_staging_and_keep_role_work_when_started_again(tmp_path, config):
    # Arrange
    origin = make_origin(tmp_path)
    _push_blueprint(origin, tmp_path / "blueprint-seed")
    checkout = tmp_path / "checkout"
    run_git("clone", "--quiet", str(origin), str(checkout))
    blueprint = checkout / RELATIVE
    home = tmp_path / "home"
    target = _real_target(config, home, origin)
    target.execute(_request(blueprint))
    (home / "work/po/plan.md").write_text("draft\n")
    po_head = run_git("rev-parse", "HEAD", cwd=home / "work/po")
    push_change(origin, "main", "intent.md", "intent\n", tmp_path / "m")

    # Act
    target.execute(_request(blueprint))

    # Assert
    staging = run_git("rev-parse", "staging", cwd=origin)
    assert run_git("rev-parse", "HEAD", cwd=home / "work/staging") == staging
    assert stat.S_IMODE((home / "work/staging/intent.md").stat().st_mode) & 0o222 == 0
    assert run_git("rev-parse", "HEAD", cwd=home / "work/po") == po_head
    assert (home / "work/po/plan.md").read_text() == "draft\n"


def test_should_keep_live_agents_resume_registered_dead_ones_and_start_the_rest_when_started(config):
    # Arrange
    registry = FakeRegistry(
        [
            make_session("po", Role.PO, "s-po", 41, display_name="Nahida"),
            make_session("architect", Role.ARCHITECT, "s-architect", 42),
            make_session("delivery-manager", Role.DELIVERY_MANAGER, "s-dm", 43, display_name="Domain Keeper"),
            make_session("review-lead", Role.REVIEW_LEAD, "s-rl", 44),
        ]
    )
    claude = FakeClaude(
        agents=[
            AgentStatus(session_id="s-po", name="Nahida", pid=41, status="idle"),
            AgentStatus(session_id="s-architect", name="Zhongli", pid=None, status=None),
        ]
    )
    mock_bus = FakeBus()
    mock_claude_config = FakeClaudeConfig(transcripts={"s-architect"})
    deploy = FakeDeployRuntime()
    target = _target(
        config,
        claude=claude,
        bus=mock_bus,
        registry=registry,
        locks=FakeLocks({"s-dm"}),
        claude_config=mock_claude_config,
        deploy=deploy,
    )

    # Act
    result = target.execute(_request())

    # Assert
    assert mock_bus.commands == [
        RequireLoginCommand(),
        SyncStagingCommand(),
        GradeReadinessCommand("start", RELATIVE),
        EnsureGeneralChannelCommand(),
        EnsureInterviewsChannelCommand(),
        SeedContactsCommand(),
        _launch("architect", resume_session_id="s-architect"),
        _launch("review-lead"),
        _launch("operations-director"),
    ]
    assert (
        "Agents running: Nahida, architect, Domain Keeper, review-lead, operations-director."
        in result.summary
    )
    assert mock_claude_config.trusted == [[WORK / role for role in ROLES]]
    assert deploy.started == 1


def test_should_start_a_flagged_non_validator_fresh_when_it_is_registered(config):
    # Arrange
    registry = FakeRegistry(
        [make_session("po", Role.PO, "s-po", 41, status=SessionStatus.DOWN, holdout_read=True)]
    )
    mock_bus = FakeBus()
    mock_claude_config = FakeClaudeConfig(transcripts={"s-po"})
    target = _target(config, bus=mock_bus, registry=registry, claude_config=mock_claude_config)

    # Act
    target.execute(_request())

    # Assert
    assert mock_bus.commands == [
        RequireLoginCommand(),
        SyncStagingCommand(),
        GradeReadinessCommand("start", RELATIVE),
        EnsureGeneralChannelCommand(),
        EnsureInterviewsChannelCommand(),
        SeedContactsCommand(),
        _launch("po"),
        _launch("architect"),
        _launch("delivery-manager"),
        _launch("review-lead"),
        _launch("operations-director"),
    ]


def test_should_name_the_agents_already_running_when_a_later_launch_is_refused(config):
    # Arrange
    mock_bus = FakeBus()
    mock_bus.failures += [
        None,
        None,
        None,
        None,
        None,
        None,
        None,
        FactoryError(ErrorCode.NAME_TAKEN, "Another live session is named Zhongli"),
    ]
    target = _target(config, bus=mock_bus)

    # Act
    error = _refusal(target)

    # Assert
    assert (error.error_code, error.message) == (
        ErrorCode.NAME_TAKEN,
        "Another live session is named Zhongli. Agents running: po",
    )
    assert mock_bus.commands == [
        RequireLoginCommand(),
        SyncStagingCommand(),
        GradeReadinessCommand("start", RELATIVE),
        EnsureGeneralChannelCommand(),
        EnsureInterviewsChannelCommand(),
        SeedContactsCommand(),
        _launch("po"),
        _launch("architect"),
    ]


def test_should_pass_the_refusal_on_unchanged_when_the_first_launch_is_refused(config):
    # Arrange
    mock_bus = FakeBus()
    taken = FactoryError(ErrorCode.NAME_TAKEN, "Another live session is named Nahida")
    mock_bus.failures += [None, None, None, None, None, None, taken]
    target = _target(config, bus=mock_bus)

    # Act
    error = _refusal(target)

    # Assert
    assert error is taken


def test_should_refuse_with_cf604_when_a_blueprint_part_exists_only_in_the_user_checkout(config):
    # Arrange
    pushed = [file for file in FULL_BLUEPRINT if not file.startswith("prds/")]
    mock_bus = FakeBus()
    target = _target(config, staging_blueprint=pushed, bus=mock_bus)

    # Act
    error = _refusal(target)

    # Assert
    assert error.error_code is ErrorCode.CONFIG_MISSING
    assert "is not pushed" in error.message
    assert "no PRD" in error.message
    assert mock_bus.commands == [
        RequireLoginCommand(),
        SyncStagingCommand(),
        GradeReadinessCommand("start", RELATIVE),
    ]


def test_should_refuse_with_cf604_when_the_blueprint_is_outside_the_product_repo(config):
    # Arrange
    mock_bus = FakeBus()
    target = _target(config, bus=mock_bus)
    request = StartFactoryRequest(BLUEPRINT)

    # Act
    act = lambda: target.execute(request)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.CONFIG_MISSING
    assert "outside the product repo" in raised.value.message
    assert mock_bus.commands == []


NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)


@pytest.mark.parametrize("mode", [ShutdownMode.STOP, ShutdownMode.RESTART])
def test_should_refuse_cf602_before_any_side_effect_when_a_stop_or_restart_runs(config, mode):
    # Arrange
    stops = FakeStops(Shutdown(stopping=True, started_at=NOW, mode=mode))
    bus, git, prepare = FakeBus(), FakeGit(), FakePrepareClaudeCode()
    target = _target(config, stops=stops, bus=bus, git=git, prepare_claude_code=prepare)

    # Act
    error = _refusal(target)

    # Assert
    assert (error.error_code, stops.cleared, bus.commands, git.calls, prepare.calls) == (
        ErrorCode.SESSION_RUNNING,
        0,
        [],
        [],
        0,
    )


def test_should_refuse_cf602_naming_the_lock_when_it_cannot_be_read(config):
    # Arrange
    locks = FakeLocks(error=PermissionError("the lock file refuses to open"))
    po = make_session("po", Role.PO, "s-po", 48211, display_name="Nahida")
    target = _target(config, registry=FakeRegistry([po]), locks=locks)

    # Act
    error = _refusal(target)

    # Assert
    assert (error.error_code, "s-po.lock" in error.message) == (ErrorCode.SESSION_RUNNING, True)


def test_should_start_when_one_session_is_being_destroyed(config):
    # Arrange
    stops = FakeStops(Shutdown(stopping=True, started_at=NOW, mode=ShutdownMode.SESSION))
    target = _target(config, stops=stops)

    # Act
    target.execute(_request())

    # Assert
    assert stops.cleared == 0


def test_should_clear_a_finished_stop_when_the_start_runs(config):
    # Arrange
    stops = FakeStops(Shutdown(stopping=False, started_at=NOW, finished_at=NOW))
    target = _target(config, stops=stops)

    # Act
    target.execute(_request())

    # Assert
    assert (stops.cleared, stops.shutdown) == (1, None)


def _started_home(tmp_path, config, **collaborators):
    """A real start on `origin`, its checkout and its Factory home, for the Role worktree cases."""
    origin = make_origin(tmp_path)
    _push_blueprint(origin, tmp_path / "blueprint-seed")
    checkout = tmp_path / "checkout"
    run_git("clone", "--quiet", str(origin), str(checkout))
    home = tmp_path / "home"
    health = FakeHealth()
    target = _real_target(config, home, origin, health, **collaborators)
    target.execute(_request(checkout / RELATIVE))
    return origin, checkout, home, health, target


def test_should_reset_a_clean_role_worktree_to_staging_when_the_start_runs(tmp_path, config):
    # Arrange
    origin, checkout, home, health, target = _started_home(tmp_path, config)
    first = run_git("rev-parse", "HEAD", cwd=home / "work/po")
    push_change(origin, "main", "intent.md", "intent\n", tmp_path / "m")

    # Act
    target.execute(_request(checkout / RELATIVE))

    # Assert
    staging = run_git("rev-parse", "staging", cwd=origin)
    assert staging != first
    assert run_git("rev-parse", "HEAD", cwd=home / "work/po") == staging
    assert health.problems() == []


def test_should_leave_a_dirty_role_worktree_and_open_the_stale_problem_when_the_start_runs(tmp_path, config):
    # Arrange
    origin, checkout, home, health, target = _started_home(tmp_path, config)
    (home / "work/po/plan.md").write_text("draft\n")
    before = run_git("rev-parse", "HEAD", cwd=home / "work/po")
    push_change(origin, "main", "intent.md", "intent\n", tmp_path / "m")

    # Act
    target.execute(_request(checkout / RELATIVE))

    # Assert
    assert run_git("rev-parse", "HEAD", cwd=home / "work/po") == before
    assert (home / "work/po/plan.md").read_text() == "draft\n"
    [problem] = health.problems()
    assert problem.key == "worktree-stale:po"
    assert str(home / "work/po") in problem.message
    assert "uncommitted change" in problem.message


def test_should_leave_a_worktree_with_an_unpushed_commit_when_the_start_runs(tmp_path, config):
    # Arrange
    origin, checkout, home, health, target = _started_home(tmp_path, config)
    (home / "work/po/plan.md").write_text("draft\n")
    run_git("add", "plan.md", cwd=home / "work/po")
    run_git("commit", "--quiet", "-m", "the Agent's plan", cwd=home / "work/po")
    committed = run_git("rev-parse", "HEAD", cwd=home / "work/po")
    push_change(origin, "main", "intent.md", "intent\n", tmp_path / "m")

    # Act
    target.execute(_request(checkout / RELATIVE))

    # Assert
    assert run_git("rev-parse", "HEAD", cwd=home / "work/po") == committed
    assert (home / "work/po/plan.md").read_text() == "draft\n"
    [problem] = health.problems()
    assert problem.key == "worktree-stale:po"
    assert "commit" in problem.message
    assert committed[:7] in problem.message


def test_should_remove_the_stale_problem_when_a_later_start_resets_the_worktree(tmp_path, config):
    # Arrange
    origin, checkout, home, health, target = _started_home(tmp_path, config)
    (home / "work/po/plan.md").write_text("draft\n")
    push_change(origin, "main", "intent.md", "intent\n", tmp_path / "m")
    target.execute(_request(checkout / RELATIVE))
    assert [problem.key for problem in health.problems()] == ["worktree-stale:po"]
    (home / "work/po/plan.md").unlink()

    # Act
    target.execute(_request(checkout / RELATIVE))

    # Assert
    assert health.problems() == []
    assert run_git("rev-parse", "HEAD", cwd=home / "work/po") == run_git("rev-parse", "staging", cwd=origin)


def test_should_create_a_missing_role_worktree_on_staging_when_the_start_runs(tmp_path, config):
    # Arrange
    origin, checkout, home, health, target = _started_home(tmp_path, config)
    shutil.rmtree(home / "work/po")
    push_change(origin, "main", "intent.md", "intent\n", tmp_path / "m")

    # Act
    target.execute(_request(checkout / RELATIVE))

    # Assert
    assert run_git("rev-parse", "HEAD", cwd=home / "work/po") == run_git("rev-parse", "staging", cwd=origin)
    assert health.problems() == []


def _commit_in(worktree: Path, name: str = "plan.md") -> str:
    (worktree / name).write_text("draft\n")
    run_git("add", name, cwd=worktree)
    run_git("commit", "--quiet", "-m", "the Agent's plan", cwd=worktree)
    return run_git("rev-parse", "HEAD", cwd=worktree).strip()


def _record_merge(home: Path, sha: str, pr: int = 7, outcome: str | None = None) -> None:
    """The record the runner writes after it squash-merges a PR at head `sha`."""
    fields = {
        "request_ref": str(uuid.uuid7()),
        "action": "merge",
        "outcome": outcome or f"PR {pr} squash-merged to staging",
        "outside_key": merge_key(pr, sha),
    }
    _real_records(FactoryHome(home)).append(
        "requests.jsonl",
        Record.create("runner", "request.done", f"runner:request-done:{pr}", fields, datetime.now(UTC)),
    )


def test_should_reset_the_worktree_when_the_runner_squash_merged_the_agents_commit(tmp_path, config):
    # Arrange
    origin, checkout, home, health, target = _started_home(tmp_path, config)
    sha = _commit_in(home / "work/po")
    run_git("push", "--quiet", str(origin), f"{sha}:refs/heads/plan/x", cwd=home / "work/po")
    _record_merge(home, sha)
    push_change(origin, "staging", "plan.md", "draft\n", tmp_path / "m")
    health.add("worktree-stale:po", "old", datetime.now(UTC))

    # Act
    target.execute(_request(checkout / RELATIVE))

    # Assert
    assert run_git("rev-parse", "HEAD", cwd=home / "work/po") == run_git("rev-parse", "staging", cwd=origin)
    assert health.problems() == []


def test_should_reset_the_worktree_when_the_agent_made_commits_before_the_merged_head(tmp_path, config):
    # Arrange
    origin, checkout, home, health, target = _started_home(tmp_path, config)
    _commit_in(home / "work/po", "first.md")
    merged = _commit_in(home / "work/po", "second.md")
    _record_merge(home, merged)
    push_change(origin, "staging", "plan.md", "draft\n", tmp_path / "m")

    # Act
    target.execute(_request(checkout / RELATIVE))

    # Assert
    assert run_git("rev-parse", "HEAD", cwd=home / "work/po") == run_git("rev-parse", "staging", cwd=origin)
    assert health.problems() == []


def test_should_leave_a_pushed_commit_alone_when_no_merge_was_recorded(tmp_path, config):
    # Arrange
    origin, checkout, home, health, target = _started_home(tmp_path, config)
    sha = _commit_in(home / "work/po")
    run_git("push", "--quiet", str(origin), f"{sha}:refs/heads/plan/x", cwd=home / "work/po")
    push_change(origin, "staging", "plan.md", "draft\n", tmp_path / "m")

    # Act
    target.execute(_request(checkout / RELATIVE))

    # Assert
    assert run_git("rev-parse", "HEAD", cwd=home / "work/po").strip() == sha
    [problem] = health.problems()
    assert problem.key == "worktree-stale:po"
    assert sha[:7] in problem.message


def test_should_leave_the_worktree_alone_when_a_commit_came_after_the_merged_head(tmp_path, config):
    # Arrange
    origin, checkout, home, health, target = _started_home(tmp_path, config)
    merged = _commit_in(home / "work/po", "first.md")
    _record_merge(home, merged)
    later = _commit_in(home / "work/po", "second.md")
    push_change(origin, "staging", "plan.md", "draft\n", tmp_path / "m")

    # Act
    target.execute(_request(checkout / RELATIVE))

    # Assert
    assert run_git("rev-parse", "HEAD", cwd=home / "work/po").strip() == later
    assert [problem.key for problem in health.problems()] == ["worktree-stale:po"]


def test_should_close_the_stale_problem_when_the_worktree_already_equals_staging(tmp_path, config):
    # Arrange
    _origin, checkout, _home, health, target = _started_home(tmp_path, config)
    health.add("worktree-stale:po", "old", datetime.now(UTC))

    # Act
    target.execute(_request(checkout / RELATIVE))

    # Assert
    assert health.problems() == []


def test_should_close_the_stale_problem_when_the_start_creates_the_worktree(tmp_path, config):
    # Arrange
    _origin, checkout, home, health, target = _started_home(tmp_path, config)
    health.add("worktree-stale:po", "old", datetime.now(UTC))
    shutil.rmtree(home / "work/po")

    # Act
    target.execute(_request(checkout / RELATIVE))

    # Assert
    assert health.problems() == []


def test_should_count_a_staged_new_file_as_a_change_when_the_start_runs(tmp_path, config):
    # Arrange
    origin, checkout, home, health, target = _started_home(tmp_path, config)
    (home / "work/po/plan.md").write_text("draft\n")
    run_git("add", "plan.md", cwd=home / "work/po")
    push_change(origin, "main", "intent.md", "intent\n", tmp_path / "m")

    # Act
    target.execute(_request(checkout / RELATIVE))

    # Assert
    assert (home / "work/po/plan.md").read_text() == "draft\n"
    [problem] = health.problems()
    assert "1 uncommitted change" in problem.message


def test_should_leave_a_named_branch_and_detach_the_worktree_when_the_start_resets_it(tmp_path, config):
    # Arrange
    origin, checkout, home, _health, target = _started_home(tmp_path, config)
    po = home / "work/po"
    run_git("switch", "--quiet", "-c", "plan/x", cwd=po)
    branch_head = run_git("rev-parse", "HEAD", cwd=po)
    push_change(origin, "main", "intent.md", "intent\n", tmp_path / "m")

    # Act
    target.execute(_request(checkout / RELATIVE))

    # Assert
    assert run_git("rev-parse", "plan/x", cwd=po) == branch_head
    assert run_git("rev-parse", "HEAD", cwd=po) == run_git("rev-parse", "staging", cwd=origin)
    assert run_git("branch", "--show-current", cwd=po) == ""


def _live_po():
    session = make_session("po", Role.PO, "s-po", 41)
    live = FakeClaude(agents=[AgentStatus(session_id="s-po", name="po", pid=41, status="idle")])
    return FakeRegistry([session]), live


def test_should_leave_a_role_worktree_alone_when_its_agent_session_is_live(tmp_path, config):
    # Arrange
    registry, live = _live_po()
    origin, checkout, home, health, target = _started_home(tmp_path, config, registry=registry, claude=live)
    before = run_git("rev-parse", "HEAD", cwd=home / "work/po")
    push_change(origin, "main", "intent.md", "intent\n", tmp_path / "m")

    # Act
    target.execute(_request(checkout / RELATIVE))

    # Assert
    assert run_git("rev-parse", "HEAD", cwd=home / "work/po") == before
    assert health.problems() == []
    assert run_git("rev-parse", "HEAD", cwd=home / "work/architect") == run_git(
        "rev-parse", "staging", cwd=origin
    )


def test_should_keep_an_open_stale_problem_when_the_agent_session_is_live(tmp_path, config):
    # Arrange
    registry, live = _live_po()
    _origin, checkout, _home, health, target = _started_home(tmp_path, config, registry=registry, claude=live)
    health.add("worktree-stale:po", "old", datetime.now(UTC))

    # Act
    target.execute(_request(checkout / RELATIVE))

    # Assert
    assert [problem.key for problem in health.problems()] == ["worktree-stale:po"]


def test_should_open_the_stale_problem_and_start_when_git_cannot_write_the_worktree(tmp_path, config):
    # Arrange
    origin, checkout, home, health, target = _started_home(tmp_path, config)
    before = run_git("rev-parse", "HEAD", cwd=home / "work/po")
    (home / "work/.git/worktrees/po/index.lock").write_text("")
    push_change(origin, "main", "intent.md", "intent\n", tmp_path / "m")

    # Act
    result = target.execute(_request(checkout / RELATIVE))

    # Assert
    assert "Agents running" in result.summary
    assert run_git("rev-parse", "HEAD", cwd=home / "work/po") == before
    [problem] = health.problems()
    assert problem.key == "worktree-stale:po"
    assert "index.lock" in problem.message


def test_should_open_the_stale_problem_and_start_when_the_worktree_is_not_registered(tmp_path, config):
    # Arrange
    _origin, checkout, home, health, target = _started_home(tmp_path, config)
    shutil.rmtree(home / "work/.git/worktrees/po")

    # Act
    result = target.execute(_request(checkout / RELATIVE))

    # Assert
    assert "Agents running" in result.summary
    [problem] = health.problems()
    assert problem.key == "worktree-stale:po"
    assert str(home / "work/po") in problem.message


def _po_needs_skill():
    need = SkillNeed("factory-po", "bmad-spec", None)
    return FakeSkills(ProductSkills(("factory-po",), (need,)), present=("bmad-spec",), present_by_product={})


def test_should_name_the_stale_blocker_when_a_stale_worktree_lacks_a_named_skill(tmp_path, config):
    # Arrange
    skills = _po_needs_skill()
    origin, checkout, home, _health, target = _started_home(tmp_path, config, skills=skills)
    (home / "work/po/plan.md").write_text("draft\n")
    skills.present_by_product[home / "work/po"] = set()
    push_change(origin, "main", "intent.md", "intent\n", tmp_path / "m")

    # Act
    act = lambda: target.execute(_request(checkout / RELATIVE))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code is ErrorCode.SKILL_MISSING
    assert "1 uncommitted change" in refused.value.message
    assert str(home / "work/po") in refused.value.message


def test_should_check_each_role_needs_in_its_own_worktree_only(config):
    # Arrange
    needs = (SkillNeed("factory-dev", "bmad-build-auto", None), SkillNeed("factory-po", "bmad-spec", None))
    skills = FakeSkills(
        ProductSkills(("factory-dev", "factory-po"), needs),
        present=("bmad-build-auto", "bmad-spec"),
        present_by_product={HOME.work / role: {"bmad-spec"} for role in ROLES},
    )
    target = _target(config, skills=skills)

    # Act
    result = target.execute(_request())

    # Assert
    assert "Agents running" in result.summary


def test_should_skip_the_reset_of_a_missing_role_worktree_when_the_start_runs(config):
    # Arrange
    mock_git = FakeGit(
        repositories={WORK, WORK / "staging", WORK / "architect"},
        refs={"HEAD": "old", "origin/staging": "new"},
    )
    mock_git.merge_bases[("origin/staging", "HEAD")] = "old"
    target = _target(config, git=mock_git)

    # Act
    target.execute(_request())

    # Assert
    resets = [call for call in mock_git.calls if call[0] == "reset_hard"]
    assert resets == [
        ("reset_hard", WORK / "staging", "origin/staging"),
        ("reset_hard", WORK / "architect", "origin/staging"),
    ]


def test_should_open_the_stale_problem_when_head_cannot_be_read(config):
    # Arrange
    health = FakeHealth()
    mock_git = FakeGit(repositories={WORK, WORK / "staging", WORK / "po"}, refs={"origin/staging": "new"})
    target = _target(config, git=mock_git, health=health)

    # Act
    target.execute(_request())

    # Assert
    assert "cannot read" in health.open["worktree-stale:po"].message
    assert ("reset_hard", WORK / "po", "origin/staging") not in mock_git.calls


def test_should_open_the_stale_problem_when_origin_staging_cannot_be_read(config):
    # Arrange
    health = FakeHealth()
    mock_git = FakeGit(repositories={WORK, WORK / "staging", WORK / "po"}, refs={"HEAD": "old"})
    target = _target(config, git=mock_git, health=health)

    # Act
    target.execute(_request())

    # Assert
    assert "cannot read" in health.open["worktree-stale:po"].message
    assert ("reset_hard", WORK / "po", "origin/staging") not in mock_git.calls


def test_should_give_each_blocker_its_own_remedy_when_the_worktree_is_stale(tmp_path, config):
    # Arrange
    origin, checkout, home, health, target = _started_home(tmp_path, config)
    (home / "work/po/plan.md").write_text("draft\n")
    _commit_in(home / "work/architect")
    (home / "work/review-lead/plan.md").write_text("draft\n")
    push_change(origin, "main", "intent.md", "intent\n", tmp_path / "m")

    # Act
    target.execute(_request(checkout / RELATIVE))

    # Assert
    messages = {problem.key: problem.message for problem in health.problems()}
    assert "Commit" in messages["worktree-stale:po"]
    assert "already merged" not in messages["worktree-stale:po"]
    assert "already merged" in messages["worktree-stale:architect"]
    assert "Push" in messages["worktree-stale:architect"]
    assert "Commit" in messages["worktree-stale:review-lead"]
    assert f"git -C {home / 'work/po'} reset --hard" in messages["worktree-stale:po"]
    assert (
        f"git -C {home / 'work/architect'} checkout --detach origin/staging"
        in messages["worktree-stale:architect"]
    )


def test_should_leave_the_worktree_alone_when_the_record_only_says_already_merged(tmp_path, config):
    # Arrange
    origin, checkout, home, health, target = _started_home(tmp_path, config)
    sha = _commit_in(home / "work/po")
    _record_merge(home, sha, outcome=already_merged_outcome(7))
    push_change(origin, "staging", "plan.md", "draft\n", tmp_path / "m")

    # Act
    target.execute(_request(checkout / RELATIVE))

    # Assert
    assert run_git("rev-parse", "HEAD", cwd=home / "work/po").strip() == sha
    assert [problem.key for problem in health.problems()] == ["worktree-stale:po"]


def test_should_leave_the_worktree_alone_and_start_when_the_requests_log_does_not_read(tmp_path, config):
    # Arrange
    origin, checkout, home, health, target = _started_home(tmp_path, config)
    sha = _commit_in(home / "work/po")
    _record_merge(home, sha)
    log = FactoryHome(home).factory_root / "requests.jsonl"
    log.unlink()
    log.mkdir()
    push_change(origin, "staging", "plan.md", "draft\n", tmp_path / "m")

    # Act
    result = target.execute(_request(checkout / RELATIVE))

    # Assert
    assert "Agents running" in result.summary
    assert run_git("rev-parse", "HEAD", cwd=home / "work/po").strip() == sha
    assert [problem.key for problem in health.problems()] == ["worktree-stale:po"]


def test_should_open_the_stale_problem_and_start_when_a_role_folder_is_not_a_worktree(tmp_path, config):
    # Arrange
    _origin, checkout, home, health, target = _started_home(tmp_path, config)
    run_git("worktree", "remove", "--force", str(home / "work/po"), cwd=home / "work")
    (home / "work/po").mkdir()
    (home / "work/po/notes.md").write_text("mine\n")

    # Act
    result = target.execute(_request(checkout / RELATIVE))

    # Assert
    assert "Agents running" in result.summary
    assert (home / "work/po/notes.md").read_text() == "mine\n"
    [problem] = health.problems()
    assert problem.key == "worktree-stale:po"
    assert str(home / "work/po") in problem.message


def test_should_name_the_running_agent_when_its_worktree_lacks_a_named_skill(tmp_path, config):
    # Arrange
    registry, live = _live_po()
    skills = _po_needs_skill()
    _origin, checkout, home, _health, target = _started_home(
        tmp_path, config, registry=registry, claude=live, skills=skills
    )
    skills.present_by_product[home / "work/po"] = set()

    # Act
    act = lambda: target.execute(_request(checkout / RELATIVE))

    # Assert
    with pytest.raises(FactoryError) as refused:
        act()
    assert refused.value.error_code is ErrorCode.SKILL_MISSING
    assert "Its Agent is running" in refused.value.message


def test_should_refuse_cf612_and_send_no_other_command_when_claude_code_is_not_logged_in(config):
    # Arrange
    bus = FakeBus()
    bus.failures = [
        FactoryError(
            ErrorCode.LOGIN_REQUIRED,
            "Claude Code is not logged in. Sign in at https://claude.com/cai/oauth/authorize?state=x, "
            "then run `celestia login --code <code>`. No session was launched.",
        )
    ]
    target = _target(config, bus=bus)

    # Act
    error = _refusal(target)

    # Assert
    assert error.error_code is ErrorCode.LOGIN_REQUIRED
    assert "claude.com/cai/oauth/authorize" in error.message
    assert bus.commands == [RequireLoginCommand()]


LAB_FIELDS = {
    "lab_id": "lab-1",
    "work_unit": "epic-9",
    "term_set": "teyvat",
    "lab_name": "Liyue",
    "dev_name": "Keqing",
    "validator_name": "Ganyu",
    "port_base": 4100,
}


def _lab(records, kind="lab.created", lab_id="lab-1", fields=None):
    selected = dict(fields or LAB_FIELDS) | {"lab_id": lab_id}
    request_id = f"runner:lab-create:{lab_id}" if kind == "lab.created" else f"runner:lab-destroy:{lab_id}"
    return records.append("labs.jsonl", Record.create("runner", kind, request_id, selected, NOW))


def _lab_home(tmp_path, *labs):
    """A Factory home whose work clone holds the named Labs' Validator worktrees."""
    home = FactoryHome(tmp_path / "home")
    for lab in labs:
        (home.work / lab / "validator").mkdir(parents=True)
    return home


def _lab_git(home, *labs):
    """A git fake that reports the named Labs' Validator folders as worktrees."""
    return FakeGit(repositories=[home.work / lab / "validator" for lab in labs])


def _validator_session(records, agent_id, session_id, when):
    fields = {"agent_id": agent_id, "session_id": session_id, "resumed": False}
    return records.append(
        record_source("sessions", agent_id=agent_id),
        Record.create("runner", "session.started", f"runner:session:{session_id}", fields, when),
    )


def _real_records(home):
    home.factory_root.mkdir(parents=True, exist_ok=True)
    return JsonlRecordRepository(
        home.factory_root, FileWriteJournal(home.registry / "write-journal.txt"), JsonschemaValidator()
    )


def _real_session_started(records, home, session_id, when):
    fields = {
        "agent_id": "lab-1-validator",
        "session_id": session_id,
        "resumed": False,
        "display_name": "Ganyu",
        "cwd": str(home.work / "lab-1" / "validator"),
        "model": "claude-sonnet-5-5",
        "effort": "high",
        "autocompact_window": 500000,
        "runtime_sha": "b" * 40,
        "transcript": str(home.claude_config / "projects" / f"{session_id}.jsonl"),
    }
    return records.append(
        record_source("sessions", agent_id="lab-1-validator"),
        Record.create("runner", "session.started", f"runner:session:{session_id}", fields, when),
    )


def _validator_launches(bus):
    return [
        command
        for command in bus.commands
        if isinstance(command, LaunchSessionCommand) and command.agent_id.endswith("-validator")
    ]


def _validator_launch(bus):
    return next(iter(_validator_launches(bus)), None)


def test_should_launch_the_app_validator_of_an_open_lab_when_start_runs(config, tmp_path):
    # Arrange
    home = _lab_home(tmp_path, "lab-1")
    records, bus = FakeRecords(), FakeBus()
    _lab(records)
    registry = FakeRegistry(
        [make_session("lab-1-validator", Role.VALIDATOR, "s-val", 55, display_name="Ganyu")]
    )
    target = _target(
        config,
        home=home,
        records=records,
        bus=bus,
        registry=registry,
        claude_config=FakeClaudeConfig(transcripts={"s-val"}),
        git=_lab_git(home, "lab-1"),
    )

    # Act
    result = target.execute(_request())

    # Assert
    command = _validator_launch(bus)
    assert (command.cwd, command.resume_session_id, command.display_name) == (
        home.work / "lab-1" / "validator",
        "s-val",
        "Ganyu",
    )
    assert "Agents running: po, architect, delivery-manager, review-lead, operations-director, Ganyu." in (
        result.summary
    )


def test_should_resume_the_validators_last_session_when_the_registry_entry_is_gone_after_a_stop(
    config, tmp_path
):
    # Arrange
    home = _lab_home(tmp_path, "lab-1")
    records, bus = FakeRecords(), FakeBus()
    _lab(records)
    _validator_session(records, "lab-1-validator", "s-old", datetime(2026, 11, 2, 8, 0, tzinfo=UTC))
    _validator_session(records, "lab-1-validator", "s-new", datetime(2026, 11, 2, 9, 0, tzinfo=UTC))
    registry = FakeRegistry(
        [make_session("lab-1-validator", Role.VALIDATOR, "s-new", 55, display_name="Ganyu")]
    )
    registry.registered.clear()
    target = _target(
        config,
        home=home,
        records=records,
        bus=bus,
        registry=registry,
        claude_config=FakeClaudeConfig(transcripts={"s-old", "s-new"}),
        git=_lab_git(home, "lab-1"),
    )

    # Act
    target.execute(_request())

    # Assert
    assert _validator_launch(bus).resume_session_id == "s-new"


def test_should_start_the_app_validator_fresh_when_its_transcript_is_gone(config, tmp_path):
    # Arrange
    home = _lab_home(tmp_path, "lab-1")
    records, bus = FakeRecords(), FakeBus()
    _lab(records)
    _validator_session(records, "lab-1-validator", "s-val", datetime(2026, 11, 2, 8, 55, tzinfo=UTC))
    target = _target(
        config,
        home=home,
        records=records,
        bus=bus,
        claude_config=FakeClaudeConfig(),
        git=_lab_git(home, "lab-1"),
    )

    # Act
    target.execute(_request())

    # Assert
    command = _validator_launch(bus)
    assert (command.cwd, command.resume_session_id) == (home.work / "lab-1" / "validator", None)


def test_should_start_the_app_validator_fresh_when_an_open_lab_has_no_session(config, tmp_path):
    # Arrange
    home = _lab_home(tmp_path, "lab-1")
    records, bus = FakeRecords(), FakeBus()
    _lab(records)
    target = _target(config, home=home, records=records, bus=bus, git=_lab_git(home, "lab-1"))

    # Act
    target.execute(_request())

    # Assert
    command = _validator_launch(bus)
    assert (command.cwd, command.resume_session_id, command.display_name) == (
        home.work / "lab-1" / "validator",
        None,
        "Ganyu",
    )


def test_should_skip_the_lab_and_open_one_problem_when_its_worktree_is_gone(config, tmp_path):
    # Arrange
    home = _lab_home(tmp_path)
    records, bus, health = FakeRecords(), FakeBus(), FakeHealth()
    _lab(records)
    target = _target(config, home=home, records=records, bus=bus, health=health)

    # Act
    target.execute(_request())

    # Assert
    assert _validator_launch(bus) is None
    assert "lab-worktree:lab-1" in health.open
    assert str(home.work / "lab-1" / "validator") in health.open["lab-worktree:lab-1"].message


def test_should_launch_no_validator_when_the_lab_is_closed(config):
    # Arrange
    records, bus = FakeRecords(), FakeBus()
    _lab(records)
    _lab(records, "lab.destroyed", fields={"work_unit": "epic-9"})
    target = _target(config, records=records, bus=bus)

    # Act
    target.execute(_request())

    # Assert
    assert _validator_launch(bus) is None


def test_should_keep_a_live_app_validator_when_the_lab_is_open(config, tmp_path):
    # Arrange
    home = _lab_home(tmp_path, "lab-1")
    records, bus = FakeRecords(), FakeBus()
    _lab(records)
    registry = FakeRegistry(
        [make_session("lab-1-validator", Role.VALIDATOR, "s-val", 55, display_name="Ganyu")]
    )
    claude = FakeClaude(agents=[AgentStatus(session_id="s-val", name="Ganyu", pid=55, status="idle")])
    health = FakeHealth()
    health.add("lab-worktree:lab-1", "gone", NOW)
    health.add("lab-launch:lab-1", "refused", NOW)
    target = _target(
        config, home=home, records=records, bus=bus, registry=registry, claude=claude, health=health
    )

    # Act
    target.execute(_request())

    # Assert
    assert _validator_launch(bus) is None
    assert "lab-worktree:lab-1" in health.open


def test_should_clear_the_lab_worktree_row_when_a_live_validator_has_its_worktree(config, tmp_path):
    # Arrange
    home = _lab_home(tmp_path, "lab-1")
    records, bus = FakeRecords(), FakeBus()
    _lab(records)
    registry = FakeRegistry(
        [make_session("lab-1-validator", Role.VALIDATOR, "s-val", 55, display_name="Ganyu")]
    )
    claude = FakeClaude(agents=[AgentStatus(session_id="s-val", name="Ganyu", pid=55, status="idle")])
    health = FakeHealth()
    health.add("lab-worktree:lab-1", "gone", NOW)
    health.add("lab-launch:lab-1", "refused", NOW)
    target = _target(
        config,
        home=home,
        records=records,
        bus=bus,
        registry=registry,
        claude=claude,
        health=health,
        git=_lab_git(home, "lab-1"),
    )

    # Act
    target.execute(_request())

    # Assert
    assert _validator_launch(bus) is None
    assert health.open == {}


def test_should_keep_the_validator_when_its_lock_is_held_without_a_listing(config, tmp_path):
    # Arrange
    home = _lab_home(tmp_path, "lab-1")
    records, bus = FakeRecords(), FakeBus()
    _lab(records)
    registry = FakeRegistry(
        [make_session("lab-1-validator", Role.VALIDATOR, "s-val", 55, display_name="Ganyu")]
    )
    target = _target(
        config, home=home, records=records, bus=bus, registry=registry, locks=FakeLocks({"s-val"})
    )

    # Act
    target.execute(_request())

    # Assert
    assert _validator_launch(bus) is None


def test_should_skip_the_resumed_validator_when_its_lock_is_held_and_the_registry_is_gone(config, tmp_path):
    # Arrange
    home = _lab_home(tmp_path, "lab-1")
    records, bus = FakeRecords(), FakeBus()
    _lab(records)
    _validator_session(records, "lab-1-validator", "s-held", NOW)
    target = _target(config, home=home, records=records, bus=bus, locks=FakeLocks({"s-held"}))

    # Act
    target.execute(_request())

    # Assert
    assert _validator_launch(bus) is None


def test_should_skip_the_resumed_validator_when_it_is_listed_live_and_the_registry_is_gone(config, tmp_path):
    # Arrange
    home = _lab_home(tmp_path, "lab-1")
    records, bus = FakeRecords(), FakeBus()
    _lab(records)
    _validator_session(records, "lab-1-validator", "s-held", NOW)
    claude = FakeClaude(agents=[AgentStatus(session_id="s-held", name="Ganyu", pid=55, status="idle")])
    target = _target(config, home=home, records=records, bus=bus, claude=claude)

    # Act
    target.execute(_request())

    # Assert
    assert _validator_launch(bus) is None


def test_should_launch_every_open_labs_validator_when_two_labs_are_open(config, tmp_path):
    # Arrange
    home = _lab_home(tmp_path, "lab-1", "lab-2")
    records, bus = FakeRecords(), FakeBus()
    _lab(records)
    _lab(records, lab_id="lab-2", fields=LAB_FIELDS | {"validator_name": "Shenhe"})
    target = _target(config, home=home, records=records, bus=bus, git=_lab_git(home, "lab-1", "lab-2"))

    # Act
    target.execute(_request())

    # Assert
    assert [(command.cwd, command.display_name) for command in _validator_launches(bus)] == [
        (home.work / "lab-1" / "validator", "Ganyu"),
        (home.work / "lab-2" / "validator", "Shenhe"),
    ]


class RefusingBus(FakeBus):
    """A bus that refuses one Agent's launch and records every other command."""

    def __init__(self, agent_id):
        super().__init__()
        self.refused = agent_id

    def execute(self, command):
        if getattr(command, "agent_id", None) == self.refused:
            self.commands.append(command)
            raise FactoryError(ErrorCode.NAME_TAKEN, "Another live session is named Ganyu")
        return super().execute(command)


def test_should_continue_to_the_next_lab_when_one_validator_is_refused(config, tmp_path):
    # Arrange
    home = _lab_home(tmp_path, "lab-1", "lab-2")
    records = FakeRecords()
    _lab(records)
    _lab(records, lab_id="lab-2", fields=LAB_FIELDS | {"validator_name": "Shenhe"})
    bus, health, power = RefusingBus("lab-1-validator"), FakeHealth(), FakePower()
    target = _target(
        config,
        home=home,
        records=records,
        bus=bus,
        health=health,
        power=power,
        git=_lab_git(home, "lab-1", "lab-2"),
    )

    # Act
    result = target.execute(_request())

    # Assert
    assert "lab-2-validator" in [command.agent_id for command in _validator_launches(bus)]
    assert "lab-launch:lab-1" in health.open
    assert "Agents running" in result.summary
    assert "Shenhe" in result.summary
    assert power.held


class OneBadLock:
    """A lock probe that cannot read one session's lock and answers every other one as free."""

    def __init__(self, bad_session):
        self.bad = bad_session

    def is_held(self, session_id):
        if session_id == self.bad:
            raise OSError("the lock file refuses to open")
        return False


def test_should_continue_to_the_next_lab_when_one_lock_cannot_be_read(config, tmp_path):
    # Arrange
    home = _lab_home(tmp_path, "lab-1", "lab-2")
    records, bus, health = FakeRecords(), FakeBus(), FakeHealth()
    _lab(records)
    _lab(records, lab_id="lab-2", fields=LAB_FIELDS | {"validator_name": "Shenhe"})
    registry = FakeRegistry(
        [make_session("lab-1-validator", Role.VALIDATOR, "s-bad", 55, display_name="Ganyu")]
    )
    target = _target(
        config,
        home=home,
        records=records,
        bus=bus,
        health=health,
        registry=registry,
        locks=OneBadLock("s-bad"),
        git=_lab_git(home, "lab-1", "lab-2"),
    )

    # Act
    target.execute(_request())

    # Assert
    assert "lab-2-validator" in [command.agent_id for command in _validator_launches(bus)]
    assert "lab-launch:lab-1" in health.open


def test_should_skip_an_empty_validator_folder_when_it_is_not_a_worktree(config, tmp_path):
    # Arrange
    home = _lab_home(tmp_path, "lab-1")
    records, bus, health = FakeRecords(), FakeBus(), FakeHealth()
    _lab(records)
    target = _target(config, home=home, records=records, bus=bus, health=health)

    # Act
    target.execute(_request())

    # Assert
    assert _validator_launch(bus) is None
    assert "lab-worktree:lab-1" in health.open
    assert "not a git worktree" in health.open["lab-worktree:lab-1"].message


def test_should_clear_the_lab_rows_when_the_lab_is_closed(config):
    # Arrange
    records, health = FakeRecords(), FakeHealth()
    _lab(records)
    _lab(records, "lab.destroyed", fields={"work_unit": "epic-9"})
    health.add("lab-worktree:lab-1", "gone", NOW)
    health.add("lab-launch:lab-1", "refused", NOW)
    health.add("sessions:lab-1-validator", "damaged", NOW)
    target = _target(config, records=records, health=health)

    # Act
    target.execute(_request())

    # Assert
    assert health.open == {}


def test_should_clear_the_labs_health_row_when_the_file_reads_again(config, tmp_path):
    # Arrange
    home = _lab_home(tmp_path, "lab-1")
    records, health = FakeRecords(), FakeHealth()
    health.add("labs", "labs.jsonl could not be read", NOW)
    health.add("lab-worktree:lab-1", "work/lab-1/validator is gone", NOW)
    _lab(records)
    target = _target(config, home=home, records=records, health=health, git=_lab_git(home, "lab-1"))

    # Act
    target.execute(_request())

    # Assert
    assert health.open == {}


def test_should_still_launch_the_shared_agents_and_open_one_problem_when_labs_jsonl_is_corrupt(config):
    # Arrange
    class BrokenRecords(FakeRecords):
        def records(self, path):
            raise FactoryError(ErrorCode.INPUT_INVALID, "labs.jsonl: the line is not an object")

    bus, health = FakeBus(), FakeHealth()
    target = _target(config, records=BrokenRecords(), bus=bus, health=health)

    # Act
    result = target.execute(_request())

    # Assert
    assert [command for command in bus.commands if isinstance(command, LaunchSessionCommand)] == [
        _launch(role) for role in ROLES
    ]
    assert list(health.open) == ["labs"]
    assert "labs.jsonl" in health.open["labs"].message
    assert "App Validator" in health.open["labs"].message
    assert "operations-director" in result.summary


def _torn_after(home, raw: bytes) -> None:
    path = home.factory_root / "labs.jsonl"
    path.write_bytes(path.read_bytes() + raw)


def test_should_launch_only_the_labs_read_whole_when_a_created_line_is_torn(config, tmp_path):
    # Arrange
    home = _lab_home(tmp_path, "lab-1")
    records = _real_records(home)
    _lab(records)
    _torn_after(home, b'{"kind":"lab.created","lab_id":"lab-2"\n')
    bus, health = FakeBus(), FakeHealth()
    target = _target(config, home=home, records=records, bus=bus, health=health, git=_lab_git(home, "lab-1"))

    # Act
    target.execute(_request())

    # Assert
    assert _validator_launch(bus).agent_id == "lab-1-validator"
    assert "labs" in health.open
    assert "readable Lab(s) were started" in health.open["labs"].message


def test_should_not_revive_a_destroyed_lab_when_its_line_is_torn(config, tmp_path):
    # Arrange
    home = _lab_home(tmp_path, "lab-1")
    records = _real_records(home)
    _lab(records)
    _torn_after(home, b'{"kind":"lab.destroyed","lab_id":"lab-1"\n')
    bus, health = FakeBus(), FakeHealth()
    target = _target(config, home=home, records=records, bus=bus, health=health, git=_lab_git(home, "lab-1"))

    # Act
    target.execute(_request())

    # Assert
    assert _validator_launch(bus) is None
    assert "labs" in health.open


def test_should_open_the_labs_problem_when_a_real_line_lacks_its_envelope(config, tmp_path):
    # Arrange
    home = _lab_home(tmp_path, "lab-1")
    records = _real_records(home)
    _lab(records)
    _torn_after(home, b'{"kind":"lab.created"}\n')
    bus, health = FakeBus(), FakeHealth()
    target = _target(config, home=home, records=records, bus=bus, health=health, git=_lab_git(home, "lab-1"))

    # Act
    target.execute(_request())

    # Assert
    assert _validator_launch(bus) is None
    assert "labs" in health.open


def test_should_launch_a_whole_lab_beside_a_kind_less_torn_tail(config, tmp_path):
    # Arrange
    home = _lab_home(tmp_path, "lab-1")
    records = _real_records(home)
    _lab(records)
    _torn_after(home, b'{"id":"x","time":"2026-11-02T08:00:00.000Z","agent":"run')
    bus, health = FakeBus(), FakeHealth()
    target = _target(config, home=home, records=records, bus=bus, health=health, git=_lab_git(home, "lab-1"))

    # Act
    result = target.execute(_request())

    # Assert
    assert _validator_launch(bus).agent_id == "lab-1-validator"
    assert "labs" in health.open
    assert "readable Lab(s) were started" in health.open["labs"].message
    assert "operations-director" in result.summary


def test_should_treat_a_torn_multi_byte_line_as_torn_instead_of_crashing(config, tmp_path):
    # Arrange
    home = _lab_home(tmp_path, "lab-1")
    records = _real_records(home)
    _lab(records)
    _torn_after(home, b"\xff\xfe\n")
    bus, health = FakeBus(), FakeHealth()
    target = _target(config, home=home, records=records, bus=bus, health=health, git=_lab_git(home, "lab-1"))

    # Act
    result = target.execute(_request())

    # Assert
    assert _validator_launch(bus).agent_id == "lab-1-validator"
    assert "labs" in health.open
    assert "operations-director" in result.summary


def test_should_say_no_validator_started_when_a_torn_line_is_beside_a_missing_worktree(config, tmp_path):
    # Arrange
    home = _lab_home(tmp_path)
    records = _real_records(home)
    _lab(records)
    _torn_after(home, b'{"kind":"lab.created","lab_id":"lab-2"\n')
    bus, health = FakeBus(), FakeHealth()
    target = _target(config, home=home, records=records, bus=bus, health=health)

    # Act
    target.execute(_request())

    # Assert
    assert _validator_launch(bus) is None
    assert "no App Validator was started" in health.open["labs"].message


def test_should_start_fresh_and_open_one_problem_when_the_sessions_log_is_damaged(config, tmp_path):
    # Arrange
    home = _lab_home(tmp_path, "lab-1")
    records = _real_records(home)
    _lab(records)
    _real_session_started(
        records, home, "11111111-1111-4111-8111-111111111111", datetime(2026, 11, 2, 8, 0, tzinfo=UTC)
    )
    path = home.factory_root / record_source("sessions", agent_id="lab-1-validator")
    path.write_bytes(path.read_bytes() + b'{"kind":"session.started"\n')
    bus, health = FakeBus(), FakeHealth()
    target = _target(
        config,
        home=home,
        records=records,
        bus=bus,
        health=health,
        claude_config=FakeClaudeConfig(transcripts={"11111111-1111-4111-8111-111111111111"}),
        git=_lab_git(home, "lab-1"),
    )

    # Act
    target.execute(_request())

    # Assert
    assert _validator_launch(bus).resume_session_id is None
    assert "sessions:lab-1-validator" in health.open
    assert "labs" not in health.open


def test_should_clear_the_sessions_problem_when_a_later_start_reads_the_log(config, tmp_path):
    # Arrange
    home = _lab_home(tmp_path, "lab-1")
    records = _real_records(home)
    _lab(records)
    _real_session_started(
        records, home, "11111111-1111-4111-8111-111111111111", datetime(2026, 11, 2, 8, 0, tzinfo=UTC)
    )
    path = home.factory_root / record_source("sessions", agent_id="lab-1-validator")
    clean = path.read_bytes()
    path.write_bytes(clean + b'{"kind":"session.started"\n')
    bus, health = FakeBus(), FakeHealth()
    target = _target(
        config,
        home=home,
        records=records,
        bus=bus,
        health=health,
        claude_config=FakeClaudeConfig(transcripts={"11111111-1111-4111-8111-111111111111"}),
        git=_lab_git(home, "lab-1"),
    )
    target.execute(_request())
    damaged = "sessions:lab-1-validator" in health.open
    path.write_bytes(clean)

    # Act
    target.execute(_request())

    # Assert
    assert damaged is True
    assert "sessions:lab-1-validator" not in health.open


PRODUCT = Path("/product")
DESIGN_FILES = [
    file for file in FULL_BLUEPRINT if not file.startswith(("design/", "architecture/arch-shop/designs"))
]


def test_should_check_the_layout_parts_in_the_product_when_the_start_names_no_path(config):
    # Arrange
    mock_bus = FakeBus()
    target = _target(config, bus=mock_bus)

    # Act
    result = target.execute(StartFactoryRequest(product_path=PRODUCT))

    # Assert
    assert result.summary.startswith("Started on /product. Agents running:")
    assert GradeReadinessCommand("start", None) in mock_bus.commands


def test_should_refuse_cf604_naming_the_part_when_a_configured_part_has_no_file(config):
    # Arrange
    layout = ProductLayout(blueprint=BlueprintGlobs(intent=("docs/intent/**",)))
    mock_git = FakeGit()
    target = _target(config, git=mock_git, layout=layout)

    # Act
    act = lambda: target.execute(StartFactoryRequest(product_path=PRODUCT))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.CONFIG_MISSING
    assert raised.value.message == "The Blueprint at /product has no intent; add them and start again"
    assert mock_git.calls == []


def test_should_find_the_design_part_when_the_layout_puts_it_outside_the_planning_folder(config):
    # Arrange
    layout = ProductLayout(blueprint=BlueprintGlobs(design=("docs/designs/**",)))
    folders = {
        BLUEPRINT: DESIGN_FILES,
        PRODUCT / "docs/designs": ["board.md"],
        WORK / "staging" / RELATIVE: DESIGN_FILES,
        WORK / "staging/docs/designs": ["board.md"],
    }
    target = _target(config, blueprints=FakeBlueprints(folders), layout=layout)

    # Act
    result = target.execute(StartFactoryRequest(product_path=PRODUCT))

    # Assert
    assert result.state == "running"


def test_should_read_the_parts_under_the_start_path_when_the_start_names_one(config):
    # Arrange
    start_path = Path(".ai-artifacts/x")
    mock_bus = FakeBus()
    folders = {PRODUCT / start_path: FULL_BLUEPRINT, WORK / "staging" / start_path: FULL_BLUEPRINT}
    target = _target(config, bus=mock_bus, blueprints=FakeBlueprints(folders))

    # Act
    result = target.execute(StartFactoryRequest(PRODUCT / start_path, start_path, PRODUCT))

    # Assert
    assert result.state == "running"
    assert GradeReadinessCommand("start", start_path) in mock_bus.commands


def test_should_refuse_cf604_naming_the_part_when_the_start_path_lacks_one(config):
    # Arrange
    start_path = Path(".ai-artifacts/x")
    files = [file for file in FULL_BLUEPRINT if not file.startswith("prds/")]
    target = _target(config, blueprints=FakeBlueprints({PRODUCT / start_path: files}))

    # Act
    act = lambda: target.execute(StartFactoryRequest(PRODUCT / start_path, start_path, PRODUCT))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.CONFIG_MISSING
    assert raised.value.message == (
        f"The Blueprint at {PRODUCT / start_path} has no PRD; add them and start again"
    )


def test_should_list_a_hidden_planning_folder_when_the_layout_renames_the_artifact_root(config, tmp_path):
    # Arrange
    layout = ProductLayout(planning_artifacts=".ai-artifacts/planning-artifacts")
    home = FactoryHome(tmp_path / "home")
    product = tmp_path / "product"
    for tree in (product, home.work / "staging"):
        for part in ("intent/i.md", "prds/p.md", "architecture/a.md", "design/d.md", "design/.hidden/x.md"):
            path = tree / ".ai-artifacts/planning-artifacts" / part
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("text\n")
    target = _target(config, home=home, blueprints=FileBlueprintRepository(), layout=layout)

    # Act
    result = target.execute(StartFactoryRequest(product_path=product))

    # Assert
    assert result.state == "running"
    assert "no spec and no Holdout Scenarios" in result.summary


def test_should_refuse_cf101_when_the_start_path_sits_in_a_factory_owned_folder(config):
    # Arrange
    start_path = Path("_bmad/plan")
    target = _target(config, blueprints=FakeBlueprints({PRODUCT / start_path: FULL_BLUEPRINT}))

    # Act
    act = lambda: target.execute(StartFactoryRequest(PRODUCT / start_path, start_path, PRODUCT))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert raised.value.message.startswith("control.start: blueprint path: '_bmad/plan' sits inside _bmad/")
