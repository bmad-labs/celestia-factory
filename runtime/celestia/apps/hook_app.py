# /// script
# requires-python = ">=3.14"
# dependencies = []
# ///
"""`celestia-hook <event>`: one Claude Code hook event, answered from stdin (05-claude-code-integration).

The Role hooks read `~/.celestia/<repo>/` through `FACTORY_HOME`, which its launch put in its environment.
The project guard (`celestia-guard`) works without one: it runs in a session the Factory did not start.
"""

import os
import sys
from collections.abc import Mapping
from pathlib import Path
from typing import Any, TextIO

# Run as a script, Python puts only apps/ on sys.path; the package root is two levels up.
RUNTIME = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(RUNTIME))

from celestia.modules.guarding import guarding_module
from celestia.modules.guarding.guarding_controller import GuardingController
from celestia.modules.guarding.models.responses.hook_decision_response import HookDecisionResponse
from celestia.shared.api.impl.runner_rpc_api import RunnerRpcApi
from celestia.shared.api.impl.spool_file_api import SpoolFileApi
from celestia.shared.domain.constants.timings import HOOK_ANSWER_TIMEOUT
from celestia.shared.domain.types.factory_home import FactoryHome
from celestia.shared.files.repositories.file_doorbell import FileDoorbell
from celestia.shared.files.repositories.json_registry_repository import JsonRegistryRepository
from celestia.shared.transports.hooks import (
    config_paths,
    hook_io,
    project_guard,
    scratchpad,
    worktree_branch,
)
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

SESSION_START = "session-start"
PRE_TOOL_USE = "pre-tool-use"
PERMISSION_REQUEST = "permission-request"
POST_TOOL_USE = "post-tool-use"
CWD_CHANGED = "cwd-changed"
FILE_CHANGED = "file-changed"
STOP = "stop"
STOP_FAILURE = "stop-failure"
PRE_COMPACT = "pre-compact"
GUARD_SESSION_START = "guard-session-start"
EVENTS = (
    SESSION_START,
    PRE_TOOL_USE,
    PERMISSION_REQUEST,
    POST_TOOL_USE,
    CWD_CHANGED,
    FILE_CHANGED,
    STOP,
    STOP_FAILURE,
    PRE_COMPACT,
    GUARD_SESSION_START,
)
USAGE = f"usage: celestia-hook <{'|'.join(EVENTS)}>"
# Exit 2 means "the doorbell rang" to Claude Code, so a usage error is 1 (05 hooks.md).
EXIT_USAGE = 1
# The project guard is shared by every repo on this Mac (01-project-structure/README.md).
CELESTIA_ROOT = Path.home() / ".celestia"


def main(
    argv: list[str] | None = None,
    environment: Mapping[str, str] = os.environ,
    source: TextIO | None = None,
    sink: TextIO | None = None,
    config_directory: Path = RUNTIME / "config",
) -> int:
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 1 or argv[0] not in EVENTS:
        print(USAGE, file=sys.stderr)
        return EXIT_USAGE
    event = argv[0]
    return hook_io.answer(
        lambda hook_input: _decide(event, hook_input, environment, config_directory),
        lambda: guarding_module.refused(event),
        source,
        sink,
    )


def _decide(
    event: str,
    hook_input: dict[str, Any],
    environment: Mapping[str, str],
    config_directory: Path,
) -> HookDecisionResponse:
    """Build what this event needs, then answer; a raise here becomes the refusal answer."""
    if event == GUARD_SESSION_START:
        return project_guard.answer(hook_input, environment, CELESTIA_ROOT)
    controller = _controller(environment, config_directory)
    if event == SESSION_START:
        return controller.session_start(hook_input, environment, os.getpid())
    if event == CWD_CHANGED:
        return controller.cwd_changed(hook_input)
    if event == FILE_CHANGED:
        return controller.file_changed(hook_input)
    if event == STOP:
        return controller.stop(hook_input, environment)
    if event == STOP_FAILURE:
        return controller.stop_failure(hook_input)
    if event == PRE_COMPACT:
        return controller.pre_compact(hook_input)
    if event == POST_TOOL_USE:
        return controller.post_tool_use(hook_input)
    if event == PERMISSION_REQUEST:
        return controller.answer_permission_request(hook_input, environment)
    return controller.pre_tool_use(hook_input, environment)


def _controller(environment: Mapping[str, str], config_directory: Path) -> GuardingController:
    home = FactoryHome(_factory_home(environment))
    return guarding_module.controller(
        JsonRegistryRepository(home.sessions_file),
        RunnerRpcApi(home.socket, answer_timeout=HOOK_ANSWER_TIMEOUT),
        SpoolFileApi(home.spool),
        config_paths.guard_paths(config_directory),
        home,
        FileDoorbell(home.doorbells),
        worktree_branch.read,
        scratchpad.root(),
    )


def _factory_home(environment: Mapping[str, str]) -> Path:
    home = environment.get("FACTORY_HOME")
    if not home:
        raise FactoryError(
            ErrorCode.SESSION_NOT_FACTORY,
            "FACTORY_HOME is not set; the Factory did not start this session",
        )
    return Path(home)


if __name__ == "__main__":
    sys.exit(main())
