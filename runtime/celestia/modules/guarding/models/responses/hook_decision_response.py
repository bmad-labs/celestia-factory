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
    def stopped(cls, error_code: ErrorCode) -> HookDecisionResponse:
        """End one `SessionStart` session, with the code the User reads."""
        return cls(0, {"continue": False, "stopReason": f"{error_code.code} {error_code.message}"})
