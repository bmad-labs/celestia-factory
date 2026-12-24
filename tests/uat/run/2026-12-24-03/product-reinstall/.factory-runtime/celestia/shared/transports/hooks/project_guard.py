"""The project guard: `~/.celestia/bin/celestia-guard session-start` (05-claude-code-integration/hooks.md).

The product repo's own `.claude/settings.json` runs it, so a `claude` a User resumes by hand in a Factory
worktree gets no session either. A session outside `~/.celestia/*/work/` is the User's own and is left alone.
"""

from collections.abc import Mapping
from pathlib import Path
from typing import Any

from celestia.modules.guarding.models.responses.hook_decision_response import HookDecisionResponse
from celestia.shared.domain.rules.session_marker import factory_worktree
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


def answer(
    hook_input: dict[str, Any], environment: Mapping[str, str], celestia_root: Path
) -> HookDecisionResponse:
    """Allow every session but a Factory worktree session whose launch wrote no marker (CF207)."""
    cwd = hook_input.get("cwd")
    if not isinstance(cwd, str) or not cwd:
        raise FactoryError(ErrorCode.INPUT_INVALID, "SessionStart input has no cwd")
    if not factory_worktree(cwd, celestia_root) or environment.get("FACTORY_SETTINGS_MARKER"):
        return HookDecisionResponse.allow()
    return HookDecisionResponse.stopped(ErrorCode.SESSION_NOT_FACTORY)
