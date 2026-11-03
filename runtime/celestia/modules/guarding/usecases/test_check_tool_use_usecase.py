import pytest

from celestia.modules.guarding.models.requests.check_tool_use_request import CheckToolUseRequest
from celestia.modules.guarding.usecases.check_tool_use_usecase import CheckToolUseUseCase
from celestia.modules.guarding.usecases.fakes import RUNNER_DOWN, FakeRunner, FakeSpool
from celestia.shared.domain.types.guard_paths import GuardPaths
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

WORKTREE = "/Users/u/.celestia/acme-shop/work/review-lead"
SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
ENVIRONMENT = {"FACTORY_AGENT_ID": "review-lead", "FACTORY_ROLE": "review-lead"}
PATHS = GuardPaths("docs/priorities.md", "docs/wiki/")
WIKI = WORKTREE + "/docs/wiki/index.md"


def _input(tool_name, tool_input, cwd=WORKTREE):
    return {
        "session_id": SESSION,
        "cwd": cwd,
        "hook_event_name": "PreToolUse",
        "tool_name": tool_name,
        "tool_input": tool_input,
    }


def _use_case(runner=None, spool=None, paths=PATHS, branch=""):
    return CheckToolUseUseCase(
        runner or FakeRunner(),
        spool or FakeSpool(),
        paths,
        new_request_id=lambda: "a" * 32,
        branch_of=lambda _worktree: branch,
    )


@pytest.mark.parametrize(
    ("tool_name", "tool_input"),
    [
        ("Write", {"file_path": WORKTREE + "/src/auth/lock.py"}),
        ("Edit", {"file_path": WORKTREE + "/docs/README.md"}),
        ("Read", {"file_path": WORKTREE + "/.github/workflows/ci.yml"}),
        ("Bash", {"command": "gh pr view 42"}),
        ("Bash", {"command": "git status"}),
        ("Bash", {"command": ""}),
        ("Grep", {"pattern": "holdout"}),
    ],
)
def test_should_allow_the_call_when_it_writes_no_protected_path_and_no_github(tool_name, tool_input):
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)

    # Act
    decision = target.execute(CheckToolUseRequest.from_hook_input(_input(tool_name, tool_input), ENVIRONMENT))

    # Assert
    assert (decision.exit_code, decision.stdout) == (0, None)
    assert runner.calls == []


@pytest.mark.parametrize(
    ("tool_name", "tool_input", "path"),
    [
        (
            "Write",
            {"file_path": WORKTREE + "/.github/workflows/ci.yml"},
            WORKTREE + "/.github/workflows/ci.yml",
        ),
        (
            "Edit",
            {"file_path": WORKTREE + "/.ai-aftifacts/planning-artifacts/intent/i.md"},
            WORKTREE + "/.ai-aftifacts/planning-artifacts/intent/i.md",
        ),
        (
            "MultiEdit",
            {"file_path": WORKTREE + "/.claude/settings.json"},
            WORKTREE + "/.claude/settings.json",
        ),
        (
            "NotebookEdit",
            {"notebook_path": WORKTREE + "/.factory-runtime/x.ipynb"},
            WORKTREE + "/.factory-runtime/x.ipynb",
        ),
        (
            "Write",
            {"path": WORKTREE + "/_bmad/custom/bmad-build-auto.toml"},
            WORKTREE + "/_bmad/custom/bmad-build-auto.toml",
        ),
        ("Write", {"file_path": WIKI}, WIKI),
        ("Write", {"file_path": WORKTREE + "/docs/priorities.md"}, WORKTREE + "/docs/priorities.md"),
    ],
)
def test_should_deny_the_call_and_report_it_when_the_write_is_outside_the_role_row(
    tool_name, tool_input, path
):
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)

    # Act
    decision = target.execute(CheckToolUseRequest.from_hook_input(_input(tool_name, tool_input), ENVIRONMENT))

    # Assert
    assert decision.exit_code == 0
    assert decision.stdout == {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"CF202 {ErrorCode.PROTECTED_PATH.message}",
        }
    }
    [(method, params)] = runner.calls
    assert (method, params["rule"]) == ("hook.alert", "protected-path")
    assert (params["agent_id"], params["session_id"], params["tool"], params["target"]) == (
        "review-lead",
        SESSION,
        tool_name,
        path,
    )


@pytest.mark.parametrize(
    ("role", "path"),
    [
        ("po", ".ai-aftifacts/planning-artifacts/epics.md"),
        ("po", ".ai-aftifacts/planning-artifacts/intent/i.md"),
        ("architect", ".ai-aftifacts/planning-artifacts/architecture/a.md"),
        ("operations-director", ".github/workflows/ci.yml"),
        ("dev", "src/auth/lock.py"),
    ],
)
def test_should_allow_a_protected_path_inside_the_role_row_when_it_is_written(role, path):
    # Arrange
    environment = {**ENVIRONMENT, "FACTORY_ROLE": role, "FACTORY_AGENT_ID": role}
    worktree = f"/Users/u/.celestia/acme-shop/work/{role}"
    runner = FakeRunner()
    target = _use_case(runner)

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(
            _input("Write", {"file_path": f"{worktree}/{path}"}, worktree), environment
        )
    )

    # Assert
    assert (decision.exit_code, decision.stdout, runner.calls) == (0, None, [])


@pytest.mark.parametrize("command", ["gh pr merge 42 --squash", "gh api -X POST repos/o/r/issues"])
def test_should_deny_the_bash_call_and_report_it_when_it_writes_to_github(command):
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(_input("Bash", {"command": command}), ENVIRONMENT)
    )

    # Assert
    assert decision.stdout == {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"CF204 {ErrorCode.GH_WRITE_DENIED.message}",
        }
    }
    [(method, params)] = runner.calls
    assert (method, params["rule"], params["tool"], params["target"]) == (
        "hook.alert",
        "gh-write",
        "Bash",
        "gh",
    )


def test_should_spool_the_alert_when_the_runner_does_not_answer():
    # Arrange
    spool = FakeSpool()
    target = _use_case(FakeRunner(error=RUNNER_DOWN), spool)

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(
            _input("Write", {"file_path": WORKTREE + "/.github/workflows/ci.yml"}), ENVIRONMENT
        )
    )

    # Assert
    assert decision.stdout is not None
    assert decision.stdout["hookSpecificOutput"]["permissionDecision"] == "deny"
    assert [report["method"] for report in spool.reports] == ["hook.alert"]
    assert spool.reports[0]["params"]["rule"] == "protected-path"
    assert spool.reports[0]["params"]["request_id"] == "a" * 32


def test_should_spool_the_alert_when_the_runner_answers_without_a_record():
    # Arrange
    spool = FakeSpool()
    target = _use_case(FakeRunner({"status": "failed", "code": "CF301"}), spool)

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(
            _input("Write", {"file_path": WORKTREE + "/.github/workflows/ci.yml"}), ENVIRONMENT
        )
    )

    # Assert
    assert decision.stdout is not None
    assert len(spool.reports) == 1


def test_should_keep_the_deny_answer_when_the_spool_also_fails():
    # Arrange
    target = _use_case(FakeRunner(error=RUNNER_DOWN), FakeSpool(error=OSError("no disk")))

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(
            _input("Write", {"file_path": WORKTREE + "/.github/workflows/ci.yml"}), ENVIRONMENT
        )
    )

    # Assert
    assert decision.stdout is not None
    assert decision.stdout["hookSpecificOutput"]["permissionDecision"] == "deny"


def test_should_cut_a_long_target_when_the_alert_is_reported():
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)
    long_path = WORKTREE + "/.github/workflows/" + "x" * 400 + ".yml"

    # Act
    target.execute(
        CheckToolUseRequest.from_hook_input(_input("Write", {"file_path": long_path}), ENVIRONMENT)
    )

    # Assert
    assert len(runner.calls[0][1]["target"]) == 300


def test_should_refuse_the_call_when_a_write_tool_names_no_path():
    # Arrange
    target = _use_case()

    # Act
    act = lambda: target.execute(CheckToolUseRequest.from_hook_input(_input("Write", {}), ENVIRONMENT))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert "names no file path" in str(raised.value)


@pytest.mark.parametrize(
    ("environment", "reason"),
    [
        ({}, "FACTORY_AGENT_ID"),
        ({"FACTORY_AGENT_ID": "review-lead"}, "FACTORY_ROLE"),
        ({"FACTORY_AGENT_ID": "x", "FACTORY_ROLE": "wizard"}, "not a Factory Role"),
    ],
)
def test_should_refuse_the_call_when_the_launch_environment_lacks_an_identity(environment, reason):
    # Arrange
    request_input = _input("Bash", {"command": "git status"})

    # Act
    act = lambda: CheckToolUseRequest.from_hook_input(request_input, environment)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert reason in str(raised.value)


def test_should_keep_the_worktree_of_a_lab_agent_when_its_role_is_dev():
    # Arrange
    worktree = "/Users/u/.celestia/acme-shop/work/lab-1/story-1-2"
    environment = {"FACTORY_AGENT_ID": "lab-1-dev", "FACTORY_ROLE": "dev"}
    runner = FakeRunner()
    target = _use_case(runner)

    # Act
    allowed = target.execute(
        CheckToolUseRequest.from_hook_input(
            _input("Write", {"file_path": f"{worktree}/src/a.py"}, worktree), environment
        )
    )
    denied = target.execute(
        CheckToolUseRequest.from_hook_input(
            _input("Write", {"file_path": f"{worktree}/.github/workflows/ci.yml"}, worktree), environment
        )
    )

    # Assert
    assert (allowed.stdout, denied.stdout is not None) == (None, True)


@pytest.mark.parametrize(
    ("worktree", "path"),
    [
        (
            "/Users/u/.celestia/acme-shop/work/lab-1/story-4-4",
            ".ai-aftifacts/implementation-artifacts/spec-4-4-the-dev-agent-builds.md",
        ),
        (
            "/Users/u/.celestia/acme-shop/work/lab-1/story-password-reset.1",
            ".ai-aftifacts/specs/spec-password-reset/stories/1-reset-by-email-link.md",
        ),
        ("/Users/u/.celestia/acme-shop/work/lab-1/story-4-4", "src/auth/lock.py"),
    ],
)
def test_should_allow_the_write_when_a_lab_dev_writes_its_own_storys_spec(worktree, path):
    # Arrange
    environment = {"FACTORY_AGENT_ID": "lab-1-dev", "FACTORY_ROLE": "dev"}
    runner = FakeRunner()
    target = _use_case(runner)

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(
            _input("Write", {"file_path": f"{worktree}/{path}"}, worktree), environment
        )
    )

    # Assert
    assert (decision.exit_code, decision.stdout, runner.calls) == (0, None, [])


@pytest.mark.parametrize(
    ("worktree", "role", "path"),
    [
        (
            "/Users/u/.celestia/acme-shop/work/lab-1/story-4-4",
            "dev",
            ".ai-aftifacts/implementation-artifacts/epic-4-context.md",
        ),
        (
            "/Users/u/.celestia/acme-shop/work/lab-1/story-4-4",
            "dev",
            ".ai-aftifacts/implementation-artifacts/factory-plan.yaml",
        ),
        (
            "/Users/u/.celestia/acme-shop/work/lab-1/story-4-4",
            "dev",
            ".ai-aftifacts/implementation-artifacts/spec-4-3-claim-the-next-ready-story.md",
        ),
        (
            "/Users/u/.celestia/acme-shop/work/lab-1/validator",
            "validator",
            ".ai-aftifacts/implementation-artifacts/spec-4-4-the-dev-agent-builds.md",
        ),
        (
            "/Users/u/.celestia/acme-shop/work/lab-1/story-4-4",
            "dev",
            ".ai-aftifacts/planning-artifacts/epics.md",
        ),
    ],
)
def test_should_deny_the_write_and_report_it_when_a_lab_role_writes_another_storys_file(worktree, role, path):
    # Arrange
    environment = {"FACTORY_AGENT_ID": f"lab-1-{role}", "FACTORY_ROLE": role}
    runner = FakeRunner()
    target = _use_case(runner)
    written = f"{worktree}/{path}"

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(_input("Write", {"file_path": written}, worktree), environment)
    )

    # Assert
    assert decision.stdout == {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"CF202 {ErrorCode.PROTECTED_PATH.message}",
        }
    }
    [(method, params)] = runner.calls
    assert (method, params["rule"], params["target"]) == ("hook.alert", "protected-path", written)


@pytest.mark.parametrize(
    ("branch", "expected"),
    [
        ("setup/ci-workflow", None),
        ("story/3-4-setup-stories-first", f"CF202 {ErrorCode.PROTECTED_PATH.message}"),
        ("", f"CF202 {ErrorCode.PROTECTED_PATH.message}"),
    ],
)
def test_should_read_the_ad23_row_of_the_branch_when_a_setup_path_is_written(branch, expected):
    # Arrange
    worktree = "/Users/u/.celestia/acme-shop/work/lab-1/story-3-4"
    environment = {"FACTORY_AGENT_ID": "lab-1-dev", "FACTORY_ROLE": "dev"}
    target = _use_case(branch=branch)

    # Act
    decision = target.execute(
        CheckToolUseRequest.from_hook_input(
            _input("Write", {"file_path": f"{worktree}/.factory-runtime/config/factory.toml"}, worktree),
            environment,
        )
    )

    # Assert
    reason = (
        None if decision.stdout is None else decision.stdout["hookSpecificOutput"]["permissionDecisionReason"]
    )
    assert reason == expected
