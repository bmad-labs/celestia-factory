import asyncio
import os
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.runner_rpc_api import RunnerRpcApi
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.shared.transports.rpc.rpc_server import RpcServer
from celestia.utils.error_codes import ErrorCode
from celestia.utils.response import Response

# Relative to the test's working folder (tmp_path): macOS caps a socket path at 104 bytes.
SOCKET = Path("registry/runner.sock")
LOCK = Path("registry/runner.lock")
AGENT = Caller("lab-1-dev", Role.DEV, "s-dev")
REACHED: list[str] = []


def _answer(caller, params):
    REACHED.append(caller.agent_id or "user")
    return Response.ok("Done", {"state": "none"})


METHODS = {"control.auth": _answer, "control.login": _answer}


@contextmanager
def serving(bind_caller):
    loop = asyncio.new_event_loop()
    executor = ThreadPoolExecutor(max_workers=1)
    target = RpcServer(
        SOCKET,
        METHODS,
        bind_caller,
        executor,
        LOCK,
        JsonschemaValidator(),
        process_chain=lambda peer_pid: [peer_pid],
    )
    thread = threading.Thread(target=loop.run_forever, daemon=True)
    thread.start()
    asyncio.run_coroutine_threadsafe(target.start(), loop).result(5)
    try:
        yield target
    finally:
        asyncio.run_coroutine_threadsafe(target.close(), loop).result(5)
        loop.call_soon_threadsafe(loop.stop)
        thread.join(5)
        loop.close()
        executor.shutdown()


def _user(chain):
    return Caller()


def _agent(chain):
    return AGENT if os.getpid() in chain else Caller()


def test_should_let_the_user_read_the_login_and_start_one(tmp_path, monkeypatch):
    # Arrange
    monkeypatch.chdir(tmp_path)
    REACHED.clear()

    # Act
    with serving(_user):
        auth = RunnerRpcApi(SOCKET).call("control.auth", {})
        login = RunnerRpcApi(SOCKET).call("control.login", {"action": "start"})

    # Assert
    assert (auth["status"], auth["data"]["state"]) == ("ok", "none")
    assert (login["status"], login["data"]["state"]) == ("ok", "none")
    assert REACHED == ["user", "user"]


def test_should_refuse_cf201_when_an_agent_calls_the_login(tmp_path, monkeypatch):
    # Arrange
    monkeypatch.chdir(tmp_path)
    REACHED.clear()

    # Act
    with serving(_agent):
        auth = RunnerRpcApi(SOCKET).call("control.auth", {})
        login = RunnerRpcApi(SOCKET).call("control.login", {"action": "start"})

    # Assert
    assert (auth["code"], login["code"]) == (ErrorCode.ROLE_NOT_ALLOWED.code,) * 2
    assert REACHED == []
