import asyncio
import json
import os
import socket
import stat
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import timedelta
from pathlib import Path

import pytest

from celestia.shared.api.impl.jsonschema_validator import JsonschemaValidator
from celestia.shared.api.impl.runner_rpc_api import RunnerRpcApi
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.shared.domain.types.product_layout import DEFAULT_LAYOUT, ProductLayout
from celestia.shared.transports.rpc.rpc_server import RpcServer, RunnerAlreadyRunningError
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError
from celestia.utils.response import Response

# Relative to the test's working folder (tmp_path): macOS caps a socket path at 104 bytes.
SOCKET = Path("registry/runner.sock")
LOCK = Path("registry/runner.lock")
AGENT = Caller("lab-1-dev", Role.DEV, "s-dev")
PO = Caller("po", Role.PO, "s-po")
DM = Caller("delivery-manager", Role.DELIVERY_MANAGER, "s-dm")
OD = Caller("operations-director", Role.OPERATIONS_DIRECTOR, "s-od")
CHANNEL_POST = {
    "request_id": "po:channel:0001",
    "channel": "general",
    "to": ["architect"],
    "topic": "Holdout",
    "text": "Read .ai-aftifacts/planning-artifacts/holdouts/HS-07.md",
}
CHANNEL_MESSAGE = {
    "request_id": "po:channel:0002",
    "channel": "general",
    "to": ["architect"],
    "topic": "Review",
    "text": "PR 42 is ready for the verdict",
}


def _echo(caller, params):
    return Response.ok("Done", {"agent_id": caller.agent_id, "params": params})


def _raise_factory_error(caller, params):
    raise FactoryError(ErrorCode.INPUT_INVALID, "blueprint_path is required")


def _crash(caller, params):
    raise RuntimeError("boom")


def _never(caller, params):
    raise AssertionError("a refused Role must not reach the handler")


METHODS = {
    "control.status": _echo,
    "control.start": _raise_factory_error,
    "control.crash": _crash,
    "agent.inbox": _echo,
    "agent.records.tail": _echo,
    "agent.channel.post": _echo,
    "agent.session-log": _echo,
    "agent.worktree.list": _never,
}


def _own_chain(peer_pid):
    return [peer_pid]


@contextmanager
def serving(
    bind_caller,
    methods=METHODS,
    executor=None,
    on_outcome=None,
    layout=DEFAULT_LAYOUT,
    process_chain=_own_chain,
):
    """Runs the server on its own event loop thread, as the runner does."""
    loop = asyncio.new_event_loop()
    executor = executor or ThreadPoolExecutor(max_workers=1)
    target = RpcServer(
        SOCKET,
        methods,
        bind_caller,
        executor,
        LOCK,
        JsonschemaValidator(),
        frozenset({"control.status"}),
        on_outcome=on_outcome,
        layout=layout,
        process_chain=process_chain,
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


def _send_raw(line: bytes) -> list[dict]:
    with socket.socket(socket.AF_UNIX, socket.SOCK_STREAM) as connection:
        connection.settimeout(5)
        connection.connect(str(SOCKET))
        connection.sendall(line)
        data = b""
        while chunk := connection.recv(65536):
            data += chunk
    return [json.loads(reply) for reply in data.splitlines()]


@pytest.fixture(autouse=True)
def short_working_folder(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)


def test_should_answer_response_shape_in_result_when_user_calls_control_method():
    # Arrange
    with serving(_user):
        target = RunnerRpcApi(SOCKET)

        # Act
        result = target.call("control.status", {"x": 1})

    # Assert
    assert result == {
        "status": "ok",
        "code": "CF000",
        "message": "Done",
        "data": {"agent_id": None, "params": {"x": 1}},
    }


def test_should_create_socket_with_mode_0600_when_server_starts():
    # Arrange
    with serving(_user):
        # Act
        mode = stat.S_IMODE(SOCKET.stat().st_mode)

    # Assert
    assert mode == 0o600
    assert not SOCKET.exists()


@pytest.mark.parametrize(
    ("line", "expected_code"),
    [
        (b"{x\n", -32700),
        (b"[]\n", -32600),
        (b'{"jsonrpc": "2.0", "method": "control.status"}\n', -32600),
        (b'{"jsonrpc": "2.0", "id": 1}\n', -32600),
        (b'{"jsonrpc": "2.0", "id": 1, "method": "control.status", "params": [1]}\n', -32600),
        (b'{"jsonrpc": "2.0", "id": 1, "method": "control.nope"}\n', -32601),
    ],
)
def test_should_answer_protocol_error_when_line_is_not_a_known_call(line, expected_code):
    # Arrange
    with serving(_user):
        # Act
        replies = _send_raw(line)

    # Assert
    assert len(replies) == 1
    assert replies[0]["error"]["code"] == expected_code
    assert "result" not in replies[0]


def test_should_answer_first_request_and_close_when_two_lines_are_sent():
    # Arrange
    call = b'{"jsonrpc": "2.0", "id": 7, "method": "control.status"}\n'
    with serving(_user):
        # Act
        replies = _send_raw(call + call)

    # Assert
    assert [reply["id"] for reply in replies] == [7]


def test_should_refuse_with_cf207_when_user_calls_agent_method():
    # Arrange
    with serving(_user):
        target = RunnerRpcApi(SOCKET)

        # Act
        result = target.call("agent.inbox", {})

    # Assert
    assert result["code"] == "CF207"


def test_should_refuse_with_cf201_when_registered_session_calls_control_method():
    # Arrange
    with serving(_agent):
        target = RunnerRpcApi(SOCKET)

        # Act
        result = target.call("control.status", {})

    # Assert
    assert result == {"status": "refused", "code": "CF201", "message": "Your Role cannot use this command"}


def test_should_hand_bound_caller_to_handler_when_registered_session_calls_agent_method():
    # Arrange
    with serving(_agent):
        target = RunnerRpcApi(SOCKET)

        # Act
        result = target.call("agent.inbox", {})

    # Assert
    assert result["data"]["agent_id"] == "lab-1-dev"


def test_should_refuse_with_cf201_when_a_role_calls_a_command_of_another_role():
    # Arrange
    with serving(_agent):
        target = RunnerRpcApi(SOCKET)

        # Act
        result = target.call("agent.session-log", {"story_id": "1-2"})

    # Assert
    assert result == {"status": "refused", "code": "CF201", "message": "Your Role cannot use this command"}


def test_should_reach_the_handler_when_the_operations_director_calls_the_session_log():
    # Arrange
    with serving(lambda chain: OD):
        target = RunnerRpcApi(SOCKET)

        # Act
        result = target.call("agent.session-log", {"agent_id": "lab-1-dev", "story_id": "1-2"})

    # Assert
    assert result == {
        "status": "ok",
        "code": "CF000",
        "message": "Done",
        "data": {
            "agent_id": "operations-director",
            "params": {"agent_id": "lab-1-dev", "story_id": "1-2"},
        },
    }


def test_should_refuse_with_cf201_when_a_lab_agent_lists_the_worktrees():
    # Arrange
    with serving(_agent):
        target = RunnerRpcApi(SOCKET)

        # Act
        result = target.call("agent.worktree.list", {"lab_id": "lab-1"})

    # Assert
    assert result == {"status": "refused", "code": "CF201", "message": "Your Role cannot use this command"}


def test_should_refuse_with_cf201_before_looking_for_a_handler_when_the_role_may_not_call_it():
    # Arrange
    with serving(_agent):
        target = RunnerRpcApi(SOCKET)

        # Act
        result = target.call("agent.contacts.set", {})

    # Assert
    assert result["code"] == "CF201"


def test_should_refuse_with_cf101_naming_the_field_when_a_value_breaks_the_schema():
    # Arrange
    with serving(lambda chain: PO):
        target = RunnerRpcApi(SOCKET)

        # Act
        result = target.call("agent.records.tail", {"record": "diary", "n": 0})

    # Assert
    assert result["status"] == "invalid"
    assert result["code"] == "CF101"
    assert result["message"].startswith("n: ")


def test_should_refuse_with_cf101_naming_the_field_when_a_required_field_is_missing():
    # Arrange
    with serving(lambda chain: PO):
        target = RunnerRpcApi(SOCKET)

        # Act
        result = target.call("agent.records.tail", {})

    # Assert
    assert result["code"] == "CF101"
    assert "'record' is a required property" in result["message"]


def test_should_refuse_with_cf103_when_an_input_text_names_a_holdout_path():
    # Arrange
    with serving(lambda chain: PO):
        target = RunnerRpcApi(SOCKET)

        # Act
        result = target.call("agent.channel.post", CHANNEL_POST)

    # Assert
    assert result == {
        "status": "refused",
        "code": "CF103",
        "message": "Holdout files are not served by Factory commands",
    }


def test_should_refuse_with_cf201_when_the_catalog_does_not_list_an_agent_method():
    # Arrange
    call = b'{"jsonrpc": "2.0", "id": 3, "method": "agent.nope"}\n'

    # Act
    with serving(lambda chain: PO):
        replies = _send_raw(call)

    # Assert
    assert replies[0]["result"]["code"] == "CF201"


def test_should_answer_method_not_found_when_the_contract_does_not_name_the_method():
    # Arrange
    call = b'{"jsonrpc": "2.0", "id": 3, "method": "hook.nope"}\n'

    # Act
    with serving(lambda chain: PO):
        replies = _send_raw(call)

    # Assert
    assert replies[0]["error"]["code"] == -32601


def test_should_answer_cf611_and_name_the_command_when_no_handler_serves_a_contract_command():
    # Arrange
    call = (
        b'{"jsonrpc": "2.0", "id": 3, "method": "agent.request",'
        b' "params": {"request_id": "dm:request:0001", "action": "sync-staging"}}\n'
    )

    # Act
    with serving(lambda chain: DM):
        replies = _send_raw(call)

    # Assert
    result = replies[0]["result"]
    assert (result["status"], result["code"]) == ("failed", "CF611")
    assert "agent.request" in result["message"]


def test_should_name_changes_when_a_merge_proposal_sends_one_change_and_reason():
    # Arrange
    params = {
        "request_id": "od:request:0001",
        "action": "merge-proposal",
        "pr": 141,
        "sha": "a" * 40,
        "change": "New.",
        "reason": "Asked.",
    }
    call = json.dumps({"jsonrpc": "2.0", "id": 3, "method": "agent.request", "params": params}) + "\n"

    # Act
    with serving(lambda chain: OD, methods=METHODS | {"agent.request": _never}):
        replies = _send_raw(call.encode())

    # Assert
    result = replies[0]["result"]
    assert result["code"] == "CF101"
    assert "'changes' is a required property" in result["message"]


def test_should_answer_cf611_when_no_handler_serves_a_contract_method_outside_the_agent_prefix():
    # Arrange
    call = b'{"jsonrpc": "2.0", "id": 3, "method": "hook.stop"}\n'

    # Act
    with serving(lambda chain: DM):
        replies = _send_raw(call)

    # Assert
    result = replies[0]["result"]
    assert (result["status"], result["code"]) == ("failed", "CF611")
    assert "hook.stop" in result["message"]


@pytest.mark.parametrize(
    ("method", "expected"),
    [
        ("control.start", {"status": "invalid", "code": "CF101", "message": "blueprint_path is required"}),
        (
            "control.crash",
            {
                "status": "failed",
                "code": "CF999",
                "message": "Unexpected error; the runner log has the detail",
            },
        ),
    ],
)
def test_should_answer_failure_in_result_when_handler_raises(method, expected):
    # Arrange
    with serving(_user):
        target = RunnerRpcApi(SOCKET)

        # Act
        result = target.call(method, {})

    # Assert
    assert result == expected


def test_should_raise_cf601_when_no_runner_listens():
    # Arrange
    target = RunnerRpcApi(SOCKET)

    # Act
    act = lambda: target.call("control.status", {})

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.RUNNER_UNAVAILABLE
    assert raised.value.message.startswith("The Factory runner is not running")
    assert target.is_running() is False


def test_should_refuse_with_cf207_when_peer_exited_before_it_was_bound():
    # Arrange
    with serving(lambda chain: None):
        target = RunnerRpcApi(SOCKET)

        # Act
        result = target.call("control.status", {})

    # Assert
    assert result["code"] == "CF207"


def test_should_answer_null_id_when_request_id_is_not_valid():
    # Arrange
    line = b'{"jsonrpc": "2.0", "id": [1], "method": "control.status"}\n'
    with serving(_user):
        # Act
        replies = _send_raw(line)

    # Assert
    assert replies[0]["id"] is None
    assert replies[0]["error"]["code"] == -32600


def test_should_answer_one_parse_error_when_line_is_longer_than_the_limit():
    # Arrange
    line = b'{"jsonrpc": "2.0", "pad": "' + b"x" * (1024 * 1024) + b'"}\n'
    with serving(_user):
        # Act
        replies = _send_raw(line)

    # Assert
    assert len(replies) == 1
    assert replies[0]["error"]["code"] == -32700


def test_should_answer_parse_error_when_json_nests_too_deep():
    # Arrange
    line = b"[" * 100_000 + b"]" * 100_000 + b"\n"
    with serving(_user):
        # Act
        replies = _send_raw(line)

    # Assert
    # The parser's nesting limit differs by 3.14 patch release: 3.14.6 raises before the request is
    # read (-32700), 3.14.8 parses it into a list that is not a request (-32600). Both are answers;
    # the point is that a deep nesting gets one and never takes the server down.
    assert replies[0]["error"]["code"] in (-32700, -32600)


def test_should_answer_status_while_worker_runs_a_long_entry():
    # Arrange
    release = threading.Event()
    executor = ThreadPoolExecutor(max_workers=1)
    executor.submit(release.wait, 10)
    with serving(_user, executor=executor):
        status_client = RunnerRpcApi(SOCKET, answer_timeout=timedelta(seconds=2))
        start_client = RunnerRpcApi(SOCKET, answer_timeout=timedelta(milliseconds=200))
        try:
            # Act
            status = status_client.call("control.status", {})
            act = lambda: start_client.call("control.start", {})

            # Assert
            assert status["status"] == "ok"
            with pytest.raises(FactoryError) as raised:
                act()
            assert raised.value.error_code is ErrorCode.RUNNER_UNAVAILABLE
        finally:
            release.set()


class LeavingPeer:
    """A caller that gives up while the worker is busy: `ps` lists it no more once `left` is set."""

    def __init__(self):
        self.left = threading.Event()

    def chain(self, peer_pid):
        return [] if self.left.is_set() else [peer_pid]


def _call_and_leave(method, methods):
    """Call `method` while the worker is busy, leave after 200 ms, then free the worker and let it finish."""
    peer = LeavingPeer()
    release = threading.Event()
    executor = ThreadPoolExecutor(max_workers=1)
    executor.submit(release.wait, 10)
    bind = lambda chain: AGENT if chain else None
    with serving(bind, methods=methods, executor=executor, process_chain=peer.chain):
        client = RunnerRpcApi(SOCKET, answer_timeout=timedelta(milliseconds=200))
        with pytest.raises(FactoryError):
            client.call(method, {})
        peer.left.set()
        release.set()
        executor.submit(lambda: None).result(5)


@pytest.mark.parametrize(
    "method",
    [
        "hook.session-start",
        "hook.pre-compact",
        "hook.message-sent",
        "hook.alert",
        "hook.stop",
        "hook.stop-failure",
    ],
)
def test_should_keep_a_hook_report_when_the_hook_left_before_the_worker_was_free(method):
    # Arrange
    kept = []
    methods = {method: lambda caller, params: kept.append(caller.agent_id) or Response.ok("Done", {})}

    # Act
    _call_and_leave(method, methods)

    # Assert
    assert kept == ["lab-1-dev"]


@pytest.mark.parametrize("method", ["hook.turn-check", "agent.inbox"])
def test_should_not_run_a_call_that_needs_its_answer_when_the_caller_left(method):
    # Arrange
    reached = []
    methods = {method: lambda caller, params: reached.append(method) or Response.ok("Done", {})}

    # Act
    _call_and_leave(method, methods)

    # Assert
    assert reached == []


def test_should_answer_the_report_when_the_first_process_list_failed():
    # Arrange
    reads = []

    def chain(peer_pid):
        reads.append(peer_pid)
        if len(reads) == 1:
            raise FactoryError(ErrorCode.UNKNOWN, "ps could not list processes")
        return [peer_pid]

    methods = {"hook.pre-compact": _echo}
    with serving(_agent, methods=methods, process_chain=chain):
        target = RunnerRpcApi(SOCKET)

        # Act
        result = target.call("hook.pre-compact", {})

    # Assert
    assert result["data"]["agent_id"] == "lab-1-dev"


def test_should_refuse_second_server_and_keep_first_socket_when_lock_is_held():
    # Arrange
    second = RpcServer(
        SOCKET,
        METHODS,
        _user,
        ThreadPoolExecutor(max_workers=1),
        LOCK,
        JsonschemaValidator(),
        process_chain=_own_chain,
    )
    with serving(_user):
        # Act
        act = lambda: asyncio.run(second.start())

        # Assert
        with pytest.raises(RunnerAlreadyRunningError):
            act()
        assert RunnerRpcApi(SOCKET).call("control.status", {})["status"] == "ok"


def test_should_refuse_with_cf201_when_a_lab_agent_declines_a_wiki_proposal():
    # Arrange
    with serving(_agent):
        target = RunnerRpcApi(SOCKET)
        params = {
            "request_id": "lab-1-dev:wiki-decline:x",
            "proposal_id": "0199a6f0-0600-7000-8000-000000000600",
            "reason": "the Dev Agent is not the Librarian",
        }

        # Act
        result = target.call("agent.wiki.decline", params)

    # Assert
    assert result == {"status": "refused", "code": "CF201", "message": "Your Role cannot use this command"}


def test_should_mark_an_outcome_when_an_outcome_method_answers_ok():
    # Arrange
    marked = []
    with serving(_agent, on_outcome=lambda caller, method: marked.append((caller.agent_id, method))):
        target = RunnerRpcApi(SOCKET)

        # Act
        result = target.call("agent.channel.post", CHANNEL_MESSAGE)

    # Assert
    assert result["status"] == "ok"
    assert marked == [("lab-1-dev", "agent.channel.post")]


def test_should_mark_nothing_when_a_read_method_answers():
    # Arrange
    marked = []
    with serving(_agent, on_outcome=lambda caller, method: marked.append(method)):
        target = RunnerRpcApi(SOCKET)

        # Act
        result = target.call("agent.inbox", {})

    # Assert
    assert result["status"] == "ok"
    assert marked == []


def test_should_mark_nothing_when_the_method_is_refused():
    # Arrange
    marked = []
    with serving(_agent, on_outcome=lambda caller, method: marked.append(method)):
        target = RunnerRpcApi(SOCKET)

        # Act
        result = target.call("agent.worktree.list", {"lab_id": "lab-1"})

    # Assert
    assert result["code"] == "CF201"
    assert marked == []


def test_should_refuse_with_cf103_when_an_input_text_names_the_configured_holdouts_folder():
    # Arrange
    post = {**CHANNEL_MESSAGE, "text": "Read qa/scenarios/HS-1.md"}
    with serving(lambda chain: PO, layout=ProductLayout(holdouts="qa/scenarios")):
        target = RunnerRpcApi(SOCKET)

        # Act
        result = target.call("agent.channel.post", post)

    # Assert
    assert result["code"] == "CF103"
