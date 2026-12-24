from dataclasses import dataclass
from typing import Any

from celestia.utils.error_codes import ErrorCode


@dataclass(frozen=True)
class HookDecisionResponse:
    """One hook answer: the exit code, the stdout JSON, and the stderr text (hook-io.schema.json)."""

    exit_code: int = 0
    stdout: dict[str, Any] | None = None
    stderr: str | None = None

    @classmethod
    def allow(cls) -> HookDecisionResponse:
        """Let the call go on; Claude Code prints nothing."""
        return cls()

    @classmethod
    def denied(cls, error_code: ErrorCode) -> HookDecisionResponse:
        """Refuse one `PreToolUse` call, with the code the Agent reads."""
        return cls(
            0,
            {
                "hookSpecificOutput": {
                    "hookEventName": "PreToolUse",
                    "permissionDecision": "deny",
                    "permissionDecisionReason": f"{error_code.code} {error_code.message}",
                }
            },
        )

    @classmethod
    def permission_allow(cls) -> HookDecisionResponse:
        """Answer one `PermissionRequest` prompt: let the call go on, with no pane prompt (D31)."""
        return cls(
            0,
            {
                "hookSpecificOutput": {
                    "hookEventName": "PermissionRequest",
                    "decision": {"behavior": "allow"},
                }
            },
        )

    @classmethod
    def permission_deny(cls, message: str) -> HookDecisionResponse:
        """Answer one `PermissionRequest` prompt: refuse the call, with the reason the Agent reads."""
        return cls(
            0,
            {
                "hookSpecificOutput": {
                    "hookEventName": "PermissionRequest",
                    "decision": {"behavior": "deny", "message": message},
                }
            },
        )

    @classmethod
    def stopped(cls, error_code: ErrorCode) -> HookDecisionResponse:
        """End one `SessionStart` session, with the code the User reads."""
        return cls(0, {"continue": False, "stopReason": f"{error_code.code} {error_code.message}"})

    @classmethod
    def watching(cls, event: str, path: str) -> HookDecisionResponse:
        """Register the one path whose change wakes the session (AD-12 step 2)."""
        return cls(0, {"hookSpecificOutput": {"hookEventName": event, "watchPaths": [path]}})

    @classmethod
    def context(cls, text: str) -> HookDecisionResponse:
        """Add one note to the turn's context, after a `PostToolUse` (D23)."""
        return cls(0, {"hookSpecificOutput": {"hookEventName": "PostToolUse", "additionalContext": text}})

    @classmethod
    def blocked(cls, reason: str) -> HookDecisionResponse:
        """Keep one `Stop` turn going, with the reason the Agent reads (`hook-io.schema.json` `stopBlock`)."""
        return cls(0, {"decision": "block", "reason": reason})

    @classmethod
    def bell(cls, line: str) -> HookDecisionResponse:
        """Ring the doorbell: exit 2 with the line on stderr, and no JSON (05 hooks.md)."""
        return cls(2, None, line)
