import json
from pathlib import Path

import pytest
from jsonschema import validate

from celestia.modules.guarding.models.requests.check_tool_use_request import CheckToolUseRequest
from celestia.modules.guarding.usecases.answer_permission_request_usecase import (
    AnswerPermissionRequestUseCase,
)
from celestia.modules.guarding.usecases.fakes import FakeRunner, FakeSpool
from celestia.modules.guarding.write_guard import WriteGuard
from celestia.shared.domain.types.guard_paths import GuardPaths
from celestia.utils.error_codes import ErrorCode

WORKTREE = "/Users/u/.celestia/acme-shop/work/operations-director"
REVIEW_WORKTREE = "/Users/u/.celestia/acme-shop/work/review-lead"
DEV_WORKTREE = "/Users/u/.celestia/acme-shop/work/lab-1/story-4-3"
HOME = "/Users/u/.celestia/acme-shop"
SESSION = "5b1eb7da-8707-4e0c-b5c1-5ef19cf9fbf2"
ENVIRONMENT = {
    "FACTORY_AGENT_ID": "operations-director",
    "FACTORY_ROLE": "operations-director",
    "FACTORY_HOME": HOME,
}
REVIEW_ENVIRONMENT = {
    "FACTORY_AGENT_ID": "review-lead",
    "FACTORY_ROLE": "review-lead",
    "FACTORY_HOME": HOME,
}
DEV_ENVIRONMENT = {"FACTORY_AGENT_ID": "lab-1-dev", "FACTORY_ROLE": "dev", "FACTORY_HOME": HOME}
PATHS = GuardPaths("docs/priorities.md", "docs/wiki/")
SCRATCHPAD_ROOT = Path("/private/tmp/claude-501")
SCHEMA = (
    Path(__file__).resolve().parents[5]
    / ".ai-aftifacts"
    / "planning-artifacts"
    / "architecture"
    / "architecture-celestia-factory-2026-10-29"
    / "designs"
    / "05-claude-code-integration"
    / "hook-io.schema.json"
)


def _input(tool_name, tool_input, cwd):
    return {
        "session_id": SESSION,
        "cwd": cwd,
        "hook_event_name": "PermissionRequest",
        "tool_name": tool_name,
        "tool_input": tool_input,
    }


def _use_case(runner=None, spool=None):
    guard = WriteGuard(
        runner or FakeRunner(),
        spool or FakeSpool(),
        PATHS,
        new_request_id=lambda: "a" * 32,
        branch_of=lambda _worktree: "",
        scratchpad_root=SCRATCHPAD_ROOT,
    )
    return AnswerPermissionRequestUseCase(guard)


def _request(tool_name, tool_input, environment=REVIEW_ENVIRONMENT, cwd=REVIEW_WORKTREE):
    return CheckToolUseRequest.from_hook_input(_input(tool_name, tool_input, cwd), environment)


def test_should_answer_allow_when_the_guard_allows_the_write():
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)
    request = _request("Edit", {"file_path": f"{REVIEW_WORKTREE}/docs/README.md"})

    # Act
    decision = target.execute(request)

    # Assert
    assert (decision.exit_code, decision.stdout) == (
        0,
        {
            "hookSpecificOutput": {
                "hookEventName": "PermissionRequest",
                "decision": {"behavior": "allow"},
            }
        },
    )
    assert runner.calls == []


def test_should_answer_deny_with_cf202_when_the_path_is_protected_for_the_role():
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)
    written = f"{REVIEW_WORKTREE}/.github/workflows/ci.yml"
    request = _request("Write", {"file_path": written})

    # Act
    decision = target.execute(request)

    # Assert
    decision_body = decision.stdout["hookSpecificOutput"]["decision"]
    assert (decision.exit_code, decision_body["behavior"]) == (0, "deny")
    assert decision_body["message"] == f"CF202 {written}: {ErrorCode.PROTECTED_PATH.message}"


def test_should_answer_deny_naming_the_tool_when_the_tool_is_not_a_write():
    # Arrange
    runner = FakeRunner()
    spool = FakeSpool()
    target = _use_case(runner, spool)
    request = _request("WebFetch", {"url": "https://example.com"})

    # Act
    decision = target.execute(request)

    # Assert
    message = (
        "CF201 WebFetch needs a permission this Role does not grant; "
        "use a `celestia` command or ask the owning Agent"
    )
    assert decision.stdout == {
        "hookSpecificOutput": {
            "hookEventName": "PermissionRequest",
            "decision": {"behavior": "deny", "message": message},
        }
    }
    assert (runner.calls, spool.reports) == ([], [])


def test_should_answer_deny_with_cf201_when_a_task_prompt_is_not_a_write():
    # Arrange
    target = _use_case()
    request = _request("Task", {"description": "build the unit"})

    # Act
    decision = target.execute(request)

    # Assert
    decision_body = decision.stdout["hookSpecificOutput"]["decision"]
    assert (decision_body["behavior"], "CF201 Task " in decision_body["message"]) == ("deny", True)
    assert decision_body["message"] == (
        "CF201 Task needs a permission this Role does not grant; "
        "use a `celestia` command or ask the owning Agent"
    )


@pytest.mark.parametrize(
    "tool_input",
    [{}, {"file_path": ""}, {"file_path": "   "}],
    ids=["no-path", "empty-path", "blank-path"],
)
def test_should_answer_deny_when_the_guard_raises(tool_input):
    # Arrange
    target = _use_case()
    request = _request("Write", tool_input)

    # Act
    decision = target.execute(request)

    # Assert
    decision_body = decision.stdout["hookSpecificOutput"]["decision"]
    assert (decision.exit_code, decision_body["behavior"]) == (0, "deny")
    assert decision_body["message"] == (
        f"{ErrorCode.GUARD_UNPARSEABLE.code} {ErrorCode.GUARD_UNPARSEABLE.message}"
    )


def test_should_report_one_alert_when_it_denies():
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)
    written = f"{REVIEW_WORKTREE}/.github/workflows/ci.yml"
    request = _request("Write", {"file_path": written})

    # Act
    target.execute(request)

    # Assert
    [(method, params)] = runner.calls
    assert (method, params["rule"], params["target"]) == ("hook.alert", "protected-path", written)


def test_should_allow_the_od_edit_of_claude_skills_factory_dev_skill_md_when_it_is_in_its_worktree():
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)
    written = f"{WORKTREE}/.claude/skills/factory-dev/SKILL.md"
    request = _request("Edit", {"file_path": written}, ENVIRONMENT, WORKTREE)

    # Act
    decision = target.execute(request)

    # Assert
    assert decision.stdout == {
        "hookSpecificOutput": {
            "hookEventName": "PermissionRequest",
            "decision": {"behavior": "allow"},
        }
    }
    assert runner.calls == []


def test_should_deny_the_dev_edit_of_claude_settings_json_with_a_reason():
    # Arrange
    runner = FakeRunner()
    target = _use_case(runner)
    written = f"{DEV_WORKTREE}/.claude/settings.json"
    request = _request("Edit", {"file_path": written}, DEV_ENVIRONMENT, DEV_WORKTREE)

    # Act
    decision = target.execute(request)

    # Assert
    decision_body = decision.stdout["hookSpecificOutput"]["decision"]
    assert (decision_body["behavior"], decision_body["message"]) == (
        "deny",
        f"CF202 {written}: {ErrorCode.PROTECTED_PATH.message}",
    )
    [(method, params)] = runner.calls
    assert (method, params["rule"]) == ("hook.alert", "protected-path")


def test_should_not_report_an_alert_when_the_deny_names_no_rule():
    # Arrange
    runner = FakeRunner()
    spool = FakeSpool()
    target = _use_case(runner, spool)
    request = _request("WebFetch", {"url": "https://example.com"})

    # Act
    target.execute(request)

    # Assert
    assert (runner.calls, spool.reports) == ([], [])


@pytest.mark.parametrize(
    ("cwd", "file_path", "expected"),
    [
        (REVIEW_WORKTREE, f"{REVIEW_WORKTREE}/src/auth/lock.py", "allow"),
        (REVIEW_WORKTREE, "src/auth/lock.py", "allow"),
        (f"{REVIEW_WORKTREE}/src", "../docs/README.md", "allow"),
        (REVIEW_WORKTREE, "/tmp/outside/lock.py", "CF210"),
        ("/tmp/elsewhere", f"{REVIEW_WORKTREE}/src/auth/lock.py", "CF210"),
    ],
    ids=[
        "root-absolute",
        "root-relative",
        "subdirectory-relative-up",
        "absolute-outside",
        "cwd-outside",
    ],
)
def test_should_judge_the_path_against_the_worktree_root_when_the_cwd_varies(cwd, file_path, expected):
    # Arrange
    target = _use_case()
    request = _request("Edit", {"file_path": file_path}, REVIEW_ENVIRONMENT, cwd)

    # Act
    decision = target.execute(request)

    # Assert
    decision_body = decision.stdout["hookSpecificOutput"]["decision"]
    if expected == "allow":
        assert decision_body == {"behavior": "allow"}
    else:
        assert (decision_body["behavior"], decision_body["message"].startswith(f"{expected} ")) == (
            "deny",
            True,
        )


@pytest.mark.parametrize(
    ("tool_name", "tool_input"),
    [
        ("Edit", {"file_path": f"{REVIEW_WORKTREE}/docs/README.md"}),
        ("Write", {"file_path": f"{REVIEW_WORKTREE}/.github/workflows/ci.yml"}),
        ("WebFetch", {"url": "https://example.com"}),
        ("Write", {}),
    ],
    ids=["allow", "protected-deny", "non-write-deny", "fail-closed-deny"],
)
def test_should_answer_a_schema_valid_permission_decision_when_any_path_answers(tool_name, tool_input):
    # Arrange
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))["$defs"]["permissionDecision"]
    target = _use_case()

    # Act
    decision = target.execute(_request(tool_name, tool_input))

    # Assert
    validate(instance=decision.stdout, schema=schema)
