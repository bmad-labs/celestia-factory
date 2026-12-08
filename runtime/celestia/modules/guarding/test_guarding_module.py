from celestia.modules.guarding.guarding_module import refused
from celestia.utils.error_codes import ErrorCode


def test_should_deny_the_tool_call_when_a_tool_hook_cannot_decide():
    # Arrange
    target = refused

    # Act
    decision = target("pre-tool-use")

    # Assert
    assert decision.stdout == {
        "hookSpecificOutput": {
            "hookEventName": "PreToolUse",
            "permissionDecision": "deny",
            "permissionDecisionReason": f"CF202 {ErrorCode.PROTECTED_PATH.message}",
        }
    }


def test_should_end_the_session_when_a_session_hook_cannot_decide():
    # Arrange
    target = refused

    # Act
    decision = target("session-start")

    # Assert
    assert decision.stdout == {
        "continue": False,
        "stopReason": f"CF207 {ErrorCode.SESSION_NOT_FACTORY.message}",
    }


def test_should_answer_nothing_when_a_report_hook_cannot_decide():
    # Arrange
    target = refused

    # Act
    decisions = [target(event) for event in ("cwd-changed", "file-changed")]

    # Assert
    assert [(decision.exit_code, decision.stdout, decision.stderr) for decision in decisions] == [
        (0, None, None),
        (0, None, None),
    ]


def test_should_answer_nothing_when_the_stop_report_cannot_decide():
    # Arrange
    target = refused

    # Act
    decision = target("stop")

    # Assert
    assert (decision.exit_code, decision.stdout, decision.stderr) == (0, None, None)


def test_should_deny_with_cf209_when_a_permission_hook_cannot_decide():
    # Arrange
    target = refused

    # Act
    decision = target("permission-request")

    # Assert
    assert decision.stdout == {
        "hookSpecificOutput": {
            "hookEventName": "PermissionRequest",
            "decision": {
                "behavior": "deny",
                "message": f"CF209 {ErrorCode.GUARD_UNPARSEABLE.message}",
            },
        }
    }
