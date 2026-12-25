import asyncio
import contextlib
import fcntl
import json
import logging
import os
from collections.abc import Callable, Mapping, Sequence
from concurrent.futures import Executor
from datetime import timedelta
from pathlib import Path
from typing import Any

from celestia.shared.domain.apis.schema_validator import SchemaValidator
from celestia.shared.domain.constants.timings import RUNNER_ANSWER_TIMEOUT
from celestia.shared.domain.rules.agent_command_catalog import CONTRACT_METHODS
from celestia.shared.domain.rules.agent_commands import AGENT_PREFIX, METHODS, may_call
from celestia.shared.domain.rules.holdout_path import first_holdout
from celestia.shared.domain.rules.turn_outcome import OUTCOME_METHODS
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, ProductLayout
from celestia.shared.domain.types.schema_violation import SchemaViolation
from celestia.utils.error_codes import ErrorCode, Status
from celestia.utils.factory_error import FactoryError
from celestia.utils.response import Response

PARSE_ERROR = -32700
INVALID_REQUEST = -32600
METHOD_NOT_FOUND = -32601
# macOS <sys/un.h>: SOL_LOCAL and LOCAL_PEERPID; Python's socket module does not name them.
SOL_LOCAL = 0
LOCAL_PEERPID = 0x002
MAX_REQUEST_BYTES = 1024 * 1024

type RpcHandler = Callable[[Caller, dict[str, Any]], Response]
type ProcessChain = Callable[[int], Sequence[int]]
type BindCaller = Callable[[Sequence[int]], Caller | None]

# The hook leaves after `HOOK_ANSWER_TIMEOUT`, and the worker can be busy for longer. Nobody sends these
# reports again, so the runner keeps one whose hook left. `hook.turn-check` is not here: it asks a question,
# and a late answer reaches nobody.
REPORT_METHODS = frozenset(
    {
        "hook.session-start",
        "hook.pre-compact",
        "hook.message-sent",
        "hook.alert",
        "hook.stop",
        "hook.stop-failure",
    }
)

logger = logging.getLogger(__name__)


class RunnerAlreadyRunningError(Exception):
    """Another runner holds the runner lock of this Factory home."""


class RpcServer:
    """The runner control socket: JSON-RPC 2.0, one JSON line in and out, one request per connection.

    The event loop only reads and writes sockets. Binding the caller and running the handler happen on
    `executor`, the runner's one worker thread, so the stores are only ever used from that thread.
    A method in `read_only_methods` reads files only; it runs on the loop's default executor, so the
    User's status never waits behind a long timer entry. The process chain of a `REPORT_METHODS` call is
    read before the call waits for the worker: a hook that left has no chain any more. An exclusive `flock` on `lock_path`, held
    while the server runs, keeps a second runner from taking the socket.
    """

    def __init__(
        self,
        socket_path: Path,
        methods: Mapping[str, RpcHandler],
        bind_caller: BindCaller,
        executor: Executor,
        lock_path: Path,
        validator: SchemaValidator,
        read_only_methods: frozenset[str] = frozenset(),
        answer_timeout: timedelta = RUNNER_ANSWER_TIMEOUT,
        on_outcome: Callable[[Caller, str], None] | None = None,
        layout: ProductLayout = DEFAULT_LAYOUT,
        *,
        process_chain: ProcessChain,
    ) -> None:
        self._socket_path = socket_path
        self._holdouts = layout.holdouts_folder
        self._lock_path = lock_path
        self._read_only_methods = read_only_methods
        self._lock: int | None = None
        self._methods = methods
        self._bind_caller = bind_caller
        self._process_chain = process_chain
        self._executor = executor
        self._answer_timeout = answer_timeout
        self._on_outcome = on_outcome
        self._validator = validator
        self._server: asyncio.Server | None = None

    async def start(self) -> None:
        """Raises RunnerAlreadyRunningError when another runner serves this home."""
        self._socket_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        self._hold_lock()
        # A socket file left by a killed runner blocks the bind; launchd runs one runner per repo.
        self._socket_path.unlink(missing_ok=True)
        # The umask makes the socket 0600 from its first moment, before the chmod below.
        previous_umask = os.umask(0o177)
        try:
            self._server = await asyncio.start_unix_server(
                self._serve, path=str(self._socket_path), limit=MAX_REQUEST_BYTES
            )
        finally:
            os.umask(previous_umask)
        os.chmod(self._socket_path, 0o600)

    async def close(self) -> None:
        if self._server is not None:
            self._server.close()
            await self._server.wait_closed()
        self._socket_path.unlink(missing_ok=True)
        if self._lock is not None:
            os.close(self._lock)
            self._lock = None

    def _hold_lock(self) -> None:
        self._lock_path.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
        descriptor = os.open(self._lock_path, os.O_RDWR | os.O_CREAT, 0o600)
        try:
            fcntl.flock(descriptor, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            os.close(descriptor)
            raise RunnerAlreadyRunningError(f"another runner holds {self._lock_path}") from None
        self._lock = descriptor

    async def _serve(self, reader: asyncio.StreamReader, writer: asyncio.StreamWriter) -> None:
        try:
            peer_pid = writer.get_extra_info("socket").getsockopt(SOL_LOCAL, LOCAL_PEERPID)
            try:
                line = await asyncio.wait_for(reader.readline(), self._answer_timeout.total_seconds())
            except ValueError:
                reply = _error(
                    None, PARSE_ERROR, f"Parse error: a request is at most {MAX_REQUEST_BYTES} bytes"
                )
            else:
                if not line:
                    return
                reply = await self._answer(line, peer_pid)
            writer.write((json.dumps(reply) + "\n").encode("utf-8"))
            await writer.drain()
        except (TimeoutError, OSError) as error:
            logger.warning("runner socket call dropped: %r", error)
        except Exception:  # a connection task must never die without a trace
            logger.exception("runner socket call failed")
        finally:
            writer.close()
            with contextlib.suppress(ConnectionError):
                await writer.wait_closed()

    async def _answer(self, line: bytes, peer_pid: int) -> dict[str, Any]:
        try:
            request = json.loads(line)
        except ValueError, RecursionError:
            return _error(None, PARSE_ERROR, "Parse error: the line is not JSON")
        problem = _request_problem(request)
        if problem is not None:
            return _error(_readable_id(request), INVALID_REQUEST, f"Invalid request: {problem}")
        method = request["method"]
        handler = self._methods.get(method)
        executor = None if method in self._read_only_methods else self._executor
        loop = asyncio.get_running_loop()
        chain = None
        if method in REPORT_METHODS:
            chain = await loop.run_in_executor(None, self._early_chain, peer_pid)
        response = await loop.run_in_executor(
            executor, self._dispatch, handler, method, request.get("params", {}), peer_pid, chain
        )
        if response is None:
            # A method the contract does not name: a protocol fault.
            return _error(request["id"], METHOD_NOT_FOUND, f"Method not found: {method}")
        return {"jsonrpc": "2.0", "id": request["id"], "result": response.to_dict()}

    def _early_chain(self, peer_pid: int) -> Sequence[int] | None:
        """The caller's process chain while it still waits; None on a fault, so the worker reads it again."""
        try:
            return self._process_chain(peer_pid)
        except FactoryError as error:
            logger.warning("the process chain of a hook did not read: %s", error.message)
            return None

    def _dispatch(
        self,
        handler: RpcHandler | None,
        method: str,
        params: dict[str, Any],
        peer_pid: int,
        chain: Sequence[int] | None,
    ) -> Response | None:
        """The answer to one call; None when `method` is not a method the contract names."""
        try:
            caller = self._bind_caller(self._process_chain(peer_pid) if chain is None else chain)
            refusal = _refusal(caller, method)
            if refusal is not None:
                return Response.failure(refusal)
            problem = _input_problem(method, params, self._validator, self._holdouts)
            if problem is not None:
                return problem
            if handler is None:
                if method not in CONTRACT_METHODS:
                    return None
                return Response.failure(
                    ErrorCode.COMMAND_NOT_BUILT,
                    f"{method} is not built yet; a later Story adds it, and no Record was changed",
                )
            answer = handler(caller, params)
            self._report_outcome(caller, method, answer)
            return answer
        except FactoryError as error:
            return Response.failure(error.error_code, error.message)
        except Exception:  # every Factory outcome travels in `result`, even a crash
            logger.exception("runner method %s failed", method)
            return Response.failure(ErrorCode.UNKNOWN)

    def _report_outcome(self, caller: Caller, method: str, answer: Response) -> None:
        """Mark one outcome method on the caller's session; a failure never changes the answer (RD-14)."""
        if (
            self._on_outcome is None
            or answer.status is not Status.OK
            or not caller.session_id
            or method not in OUTCOME_METHODS
        ):
            return
        try:
            self._on_outcome(caller, method)
        except Exception:  # the handler already answered; the turn check catches a miss
            logger.exception("runner method %s answered, but its outcome was not marked", method)


def _readable_id(request: Any) -> str | int | None:
    """The request's id when it is a valid one; JSON-RPC answers null otherwise."""
    if not isinstance(request, dict):
        return None
    request_id = request.get("id")
    return request_id if isinstance(request_id, str | int) and not isinstance(request_id, bool) else None


def _request_problem(request: Any) -> str | None:
    if not isinstance(request, dict) or request.get("jsonrpc") != "2.0":
        return 'not a JSON-RPC 2.0 object with "jsonrpc": "2.0"'
    if _readable_id(request) is None:
        return '"id" must be a string or an integer; every call is answered'
    if not isinstance(request.get("method"), str):
        return '"method" must be a string'
    if not isinstance(request.get("params", {}), dict):
        return '"params" must be an object (by name)'
    return None


def _refusal(caller: Caller | None, method: str) -> ErrorCode | None:
    """`control.*` is for the User only; `agent.*` only for the Roles `_api.json` lists (AD-2, D19).

    A caller that could not be bound gets nothing.
    """
    if caller is None:
        return ErrorCode.SESSION_NOT_FACTORY
    is_control = method.startswith("control.")
    if caller.is_user:
        return None if is_control else ErrorCode.SESSION_NOT_FACTORY
    if is_control:
        return ErrorCode.ROLE_NOT_ALLOWED
    if method.startswith(AGENT_PREFIX) and not may_call(caller.role, method):
        # Before the handler lookup: a Role learns nothing about a command it may not call.
        return ErrorCode.ROLE_NOT_ALLOWED
    return None


def _input_problem(
    method: str, params: dict[str, Any], validator: SchemaValidator, holdouts: str
) -> Response | None:
    """`CF101` for input that breaks the command's schema, `CF103` for a holdout path (AD-10)."""
    if not method.startswith(AGENT_PREFIX):
        return None
    command = METHODS.get(method)
    if command is None:
        return None
    violation = validator.first_violation(params, command.schema)
    if violation is not None:
        return Response.failure(ErrorCode.INPUT_INVALID, _input_message(violation))
    if first_holdout(params, holdouts) is not None:
        return Response.failure(ErrorCode.HOLDOUT_PATH_REFUSED)
    return None


def _input_message(violation: SchemaViolation) -> str:
    """`CF101` names the field of the first violation, so the Agent can fix it and call again."""
    field = ".".join(str(part) for part in violation.path)
    named = f"{field}: " if field else ""
    return f"{named}{violation.reason}; fix the named field and call again"


def _error(request_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": code, "message": message}}
