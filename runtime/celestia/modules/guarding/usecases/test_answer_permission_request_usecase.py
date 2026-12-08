from pathlib import Path

from celestia.modules.guarding.models.requests.check_tool_use_request import CheckToolUseRequest
from celestia.modules.guarding.usecases.answer_permission_request_usecase import (
    AnswerPermissionRequestUseCase,
)
from celestia.modules.guarding.usecases.fakes import FakeRunner, FakeSpool
from celestia.modules.guarding.write_guard import WriteGuard
from celestia.shared.domain.types.guard_paths import GuardPaths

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
    assert decision_body["message"].startswith("CF202 ")


def test_should_answer_deny_naming_the_tool_when_the_tool_is_not_a_write():
    # Arrange
    runner = FakeRunner()
    spool = FakeSpool()
    target = _use_case(runner, spool)
    request = _request("WebFetch", {"url": "https://example.com"})

    # Act
    decision = target.execute(request)

    # Assert
    message = "WebFetch is not in this Role's allowed tools; use a `celestia` command or ask the owning Agent"
    assert decision.stdout == {
        "hookSpecificOutput": {
            "hookEventName": "PermissionRequest",
            "decision": {"behavior": "deny", "message": message},
        }
    }
    assert (runner.calls, spool.reports) == ([], [])


def test_should_answer_deny_when_the_guard_raises():
    # Arrange
    target = _use_case()
    request = _request("Write", {})

    # Act
    decision = target.execute(request)

    # Assert
    decision_body = decision.stdout["hookSpecificOutput"]["decision"]
    assert (decision.exit_code, decision_body["behavior"]) == (0, "deny")
    assert decision_body["message"].startswith("CF209 ")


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
    assert (decision_body["behavior"], ".claude/settings.json" in decision_body["message"]) == (
        "deny",
        True,
    )
    assert "CF202" in decision_body["message"]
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
