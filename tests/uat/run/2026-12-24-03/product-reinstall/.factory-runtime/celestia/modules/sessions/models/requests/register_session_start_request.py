from dataclasses import dataclass
from typing import Any

from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

SOURCES = ("startup", "resume", "clear", "compact")
# A startup or resume starts a new turn, so its registry entry holds no last-stop mark. A resume keeps
# the last outcome mark; only `/clear` starts a new session and clears it.
RESET_SOURCES = ("startup", "resume")
# A resume continues the same session: the turn resets but the last outcome mark survives.
SOURCE_RESUME = "resume"
# A `/clear` starts a new session id inside the same `claude` process.
SOURCE_CLEAR = "clear"
# A compaction just finished: the session must restore its state (D23).
SOURCE_COMPACT = "compact"


@dataclass(frozen=True)
class RegisterSessionStartRequest:
    """One `hook.session-start` report: what Claude Code started and which socket it answers on.

    `caller_session_id` is the session the socket bound from the hook's process tree; the report's
    `session_id` must be that session, so a hook cannot register another Agent's socket.
    """

    session_id: str
    pid: int
    source: str
    marker: str
    cwd: str
    caller_session_id: str | None
    messaging_socket: str | None = None
    messaging_token: str | None = None

    @classmethod
    def from_params(cls, params: dict[str, Any], caller: Caller) -> RegisterSessionStartRequest:
        text = {name: params.get(name) for name in ("session_id", "source", "marker", "cwd")}
        missing = [name for name, value in text.items() if not isinstance(value, str) or not value]
        if missing:
            raise FactoryError(ErrorCode.INPUT_INVALID, f"hook.session-start: missing {', '.join(missing)}")
        if text["source"] not in SOURCES:
            raise FactoryError(
                ErrorCode.INPUT_INVALID, f"hook.session-start: unknown source {text['source']!r}"
            )
        pid = params.get("pid")
        if not isinstance(pid, int) or isinstance(pid, bool) or pid < 1:
            raise FactoryError(ErrorCode.INPUT_INVALID, "hook.session-start: pid is not a process id")
        socket = params.get("messaging_socket")
        token = params.get("messaging_token")
        return cls(
            session_id=text["session_id"],
            pid=pid,
            source=text["source"],
            marker=text["marker"],
            cwd=text["cwd"],
            caller_session_id=caller.session_id,
            messaging_socket=socket if isinstance(socket, str) and socket else None,
            messaging_token=token if isinstance(token, str) and token else None,
        )
