from collections.abc import Callable
from typing import Any

from celestia.modules.sessions.sessions_controller import SessionsController
from celestia.shared.domain.types.caller import Caller
from celestia.utils.response import Response


def rpc_methods(
    controller: SessionsController,
) -> dict[str, Callable[[Caller, dict[str, Any]], Response]]:
    return {
        "hook.session-start": controller.hook_session_start,
        "hook.pre-compact": controller.hook_pre_compact,
        "hook.turn-check": controller.hook_turn_check,
        "agent.final-save": controller.final_save,
        "agent.turn.done": controller.turn_done,
    }


def timer_entries(controller: SessionsController) -> dict[str, dict[str, Callable[[], object]]]:
    """Entries per runner timer, each named `<module>.<timer>`.

    The stop entry runs first: a session it ends is gone from the registry before the refresh reads it,
    and the refresh keeps every status while a stop is recorded. The sleep entry runs before the
    refresh, which is the recovery pass that checks every `claude` pid and resumes the sessions that
    died (AD-1, AD-12). The compaction entry reads the status the refresh just saved. The restart entry
    runs last: it reads the steps the stop entry advanced, and its relaunch registers a session the
    refresh of the next tick then follows.

    The `loop` entry retries an Epic restart a refusal held back. It runs on the slower timer because a
    held restart waits for a Story or a review to end, and the tick's own stop entry is what advances the
    steps once it lands.
    """
    return {
        "tick": {
            "sessions.stop-sessions": controller.advance_stop,
            "sessions.recover-after-sleep": controller.recover_after_sleep,
            "sessions.refresh-status": controller.refresh_status,
            "sessions.compact-sessions": controller.compact,
            "sessions.restart-on-signal": controller.restart_on_signal,
        },
        "loop": {"sessions.epic-restart": controller.epic_restart},
    }
