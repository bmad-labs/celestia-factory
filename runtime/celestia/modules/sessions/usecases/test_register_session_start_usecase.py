import pytest

from celestia.modules.sessions.models.requests.register_session_start_request import (
    RegisterSessionStartRequest,
)
from celestia.modules.sessions.usecases.fakes import FakeRegistry
from celestia.modules.sessions.usecases.register_session_start_usecase import (
    RegisterSessionStartUseCase,
)
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
CWD = "/Users/u/.celestia/acme-shop/work/po"
SOCKET = "/private/tmp/claude-501/msg-48211.sock"
PARAMS = {
    "session_id": SESSION,
    "pid": 48221,
    "source": "startup",
    "marker": "n-1",
    "messaging_socket": SOCKET,
    "cwd": CWD,
}
CALLER = Caller("po", Role.PO, SESSION)


def _case(marker="n-1", socket=None, sessions=None):
    registered = [make_session("po", Role.PO, SESSION, 1001, marker=marker, messaging_socket=socket)]
    registry = FakeRegistry(registered if sessions is None else sessions)
    return RegisterSessionStartUseCase(registry), registry


def test_should_save_the_messaging_socket_when_the_marker_and_the_session_match():
    # Arrange
    target, registry = _case()

    # Act
    presenter = target.execute(RegisterSessionStartRequest.from_params(PARAMS, CALLER))

    # Assert
    assert presenter.to_data() == {"decision": "allow"}
    [saved] = registry.saved
    assert (saved.agent_id, saved.messaging_socket) == ("po", SOCKET)


def test_should_save_nothing_when_the_socket_is_already_saved():
    # Arrange
    target, registry = _case(socket=SOCKET)

    # Act
    target.execute(RegisterSessionStartRequest.from_params(PARAMS, CALLER))

    # Assert
    assert registry.saved == []


def test_should_keep_the_socket_when_a_report_carries_none():
    # Arrange
    target, registry = _case(socket=SOCKET)
    params = {name: value for name, value in PARAMS.items() if name != "messaging_socket"}

    # Act
    target.execute(RegisterSessionStartRequest.from_params(params, CALLER))

    # Assert
    assert registry.saved == []


def test_should_rebind_the_bound_entry_when_a_clear_reports_a_new_session():
    # Arrange
    target, registry = _case()
    new_session = "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e"
    params = {
        **PARAMS,
        "session_id": new_session,
        "source": "clear",
        "messaging_socket": "/private/tmp/claude-501/msg-48211-clear.sock",
    }

    # Act
    presenter = target.execute(RegisterSessionStartRequest.from_params(params, CALLER))

    # Assert
    assert presenter.to_data() == {"decision": "allow"}
    [saved] = registry.saved
    assert (saved.agent_id, saved.session_id) == ("po", new_session)
    assert saved.messaging_socket == "/private/tmp/claude-501/msg-48211-clear.sock"


def test_should_refuse_with_cf207_when_a_clear_report_carries_another_marker():
    # Arrange
    target, registry = _case(marker="n-2")
    params = {**PARAMS, "session_id": "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e", "source": "clear"}

    # Act
    act = lambda: target.execute(RegisterSessionStartRequest.from_params(params, CALLER))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY
    assert registry.saved == []


@pytest.mark.parametrize(
    ("marker", "caller"),
    [
        ("n-2", CALLER),
        ("n-1", Caller("po", Role.PO, "1b2c3d4e-5f6a-4b7c-8d9e-0f1a2b3c4d5e")),
        ("n-1", Caller()),
    ],
    ids=["wrong-marker", "another-session", "unbound-caller"],
)
def test_should_refuse_with_cf207_and_save_nothing_when_the_report_does_not_match(marker, caller):
    # Arrange
    target, registry = _case(marker=marker)

    # Act
    act = lambda: target.execute(RegisterSessionStartRequest.from_params(PARAMS, caller))

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY
    assert registry.saved == []


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"session_id": ""}, "missing session_id"),
        ({"source": "teleport"}, "unknown source"),
        ({"cwd": None}, "missing"),
        ({"marker": None}, "missing"),
        ({"pid": 0}, "pid is not a process id"),
        ({"pid": "48221"}, "pid is not a process id"),
    ],
    ids=["no-session", "unknown-source", "no-cwd", "no-marker", "pid-zero", "pid-text"],
)
def test_should_refuse_with_cf101_when_the_report_breaks_the_contract(change, message):
    # Arrange
    params = PARAMS | change

    # Act
    act = lambda: RegisterSessionStartRequest.from_params(params, CALLER)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert message in raised.value.message


def test_should_save_the_messaging_token_with_the_socket_when_the_report_carries_one():
    # Arrange
    target, registry = _case()

    # Act
    target.execute(RegisterSessionStartRequest.from_params({**PARAMS, "messaging_token": "tok-1"}, CALLER))

    # Assert
    [saved] = registry.saved
    assert (saved.messaging_socket, saved.messaging_token) == (SOCKET, "tok-1")
