import json
import logging
from datetime import UTC, datetime, timedelta

import pytest

from celestia.modules.sessions.commands.handlers.wake_agent_handler import (
    BELL,
    KEYS,
    SOCKET,
    WakeAgentHandler,
)
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.modules.sessions.usecases.fakes import FakeRecords, FakeRegistry, FakeTmux
from celestia.shared.domain.entities.config import TimeoutSettings
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.doorbell import checkpoint_message, line
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.domain.types.agent_status import AgentStatus
from celestia.shared.domain.types.health_problem import HealthProblem
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
SOCKET_PATH = "/private/tmp/claude-501/msg-48211.sock"
REFUSED_SOCKET = FactoryError(ErrorCode.UNKNOWN, "the inbox socket did not take the wake")
NO_BELL = FactoryError(ErrorCode.UNKNOWN, "the bell folder is not writable")
ITEM = {
    "to": "po",
    "item": "help",
    "ref": "0199a6f0-0100-7000-8000-000000000100",
    "summary": "The Delivery Manager asks about the board.",
}


class Clock:
    """The handler's `now`: a test moves it to the next tick without waiting."""

    def __init__(self, at=NOW):
        self.at = at

    def __call__(self):
        return self.at

    def advance(self, seconds):
        self.at += timedelta(seconds=seconds)


class FakeConfig:
    class Factory:
        claude_code_version = "2.1.308"
        timeouts = TimeoutSettings()

    factory = Factory()
    error = None

    def load(self):
        if self.error is not None:
            raise self.error
        return self


class FakeHealth:
    """The open problems by key, as `registry/health.json` holds them."""

    def __init__(self, error=None):
        self.open = {}
        self.added = []
        self.removed = []
        self.error = error
        self.problems_error = None

    def problems(self):
        if self.problems_error is not None:
            raise self.problems_error
        return list(self.open.values())

    def add(self, key, message, now):
        if self.error is not None:
            raise self.error
        self.added.append(key)
        self.open[key] = HealthProblem(key, message, now)

    def remove(self, key):
        self.removed.append(key)
        self.open.pop(key, None)


class FakeAgents:
    """Answers one status per call, the last one repeating; `before` lists other live Agents."""

    def __init__(self, *statuses, pid=1001, before=()):
        self.statuses = list(statuses) or [None]
        self.pid = pid
        self.before = list(before)
        self.calls = 0
        self.error = None

    def agents(self, pin):
        if self.error is not None:
            raise self.error
        status = self.statuses[min(self.calls, len(self.statuses) - 1)]
        self.calls += 1
        own = [] if status is None else [AgentStatus(SESSION, "Nahida", self.pid, status)]
        return [*self.before, *own]


class FakeMessaging:
    def __init__(self, error=None):
        self.error = error
        self.lines = []
        self.tokens = []

    def send_line(self, socket_path, line, token=None):
        if self.error is not None:
            raise self.error
        self.lines.append((socket_path, line))
        self.tokens.append(token)


class FakeDoorbell:
    def __init__(self, error=None):
        self.error = error
        self.rung = []

    def ring(self, agent_id, line):
        if self.error is not None:
            raise self.error
        self.rung.append((agent_id, line))

    def last_line(self, agent_id):
        return None


class FakeSnapshots:
    def __init__(self, document=None, error=None):
        self.document = document
        self.error = error

    def read(self, name):
        if self.error is not None:
            raise self.error
        return self.document

    def replace(self, name, document):
        self.document = document


class UnreadableTmux(FakeTmux):
    """The tmux server refuses the reads the keys gate makes."""

    def last_client_activity(self):
        raise FactoryError(ErrorCode.UNKNOWN, "tmux list-clients failed: error connecting")


def _records(kinds=("help",)):
    records = FakeRecords()
    for number, kind in enumerate(kinds):
        records.append(
            inbox_log("po"),
            Record.create(
                "architect", "inbox.item", f"architect:inbox:item-{number}", {**ITEM, "item": kind}, NOW
            ),
        )
    return records


def _ack(records, *items):
    records.append(
        inbox_log("po"),
        Record.create(
            "po",
            "inbox.acked",
            f"po:inbox-ack:{items[0].id}:{len(items)}",
            {"items": [item.id for item in items]},
            NOW,
        ),
    )


def _handler(
    agents=None,
    messaging=None,
    doorbell=None,
    tmux=None,
    records=None,
    control=None,
    snapshots=None,
    config=None,
    socket: bool = True,
    token=None,
    sessions=None,
    clock=None,
    health=None,
):
    entry = make_session(
        "po",
        Role.PO,
        SESSION,
        1001,
        display_name="Nahida",
        window_id="@7",
        status=SessionStatus.IDLE,
        messaging_socket=SOCKET_PATH if socket else None,
        messaging_token=token,
    )
    return WakeAgentHandler(
        config or FakeConfig(),
        agents or FakeAgents("idle"),
        tmux or FakeTmux(),
        FakeRegistry([entry] if sessions is None else sessions),
        records or _records(),
        snapshots or FakeSnapshots(control),
        messaging or FakeMessaging(),
        doorbell or FakeDoorbell(),
        health or FakeHealth(),
        now=clock or Clock(),
    )


def test_should_send_one_socket_line_and_no_bell_or_key_when_the_socket_works():
    # Arrange
    messaging, doorbell, tmux = FakeMessaging(), FakeDoorbell(), FakeTmux()
    target = _handler(messaging=messaging, doorbell=doorbell, tmux=tmux)

    # Act
    result = target.execute(WakeAgentCommand("po"))

    # Assert
    assert (result.wake_id, result.step) == ("w-1", SOCKET)
    [(path, body)] = messaging.lines
    assert path == SOCKET_PATH
    assert json.loads(body) == {
        "type": "user",
        "message": {"role": "user", "content": line("w-1")},
    }
    assert (doorbell.rung, tmux.typed, tmux.enters) == ([], [], 0)


def test_should_send_nothing_inside_the_window_and_ring_the_next_rung_after_it():
    # Arrange
    clock = Clock()
    messaging, doorbell = FakeMessaging(), FakeDoorbell()
    target = _handler(messaging=messaging, doorbell=doorbell, clock=clock)

    # Act
    first = target.execute(WakeAgentCommand("po"))
    inside = target.execute(WakeAgentCommand("po"))
    clock.advance(5)
    still_inside = target.execute(WakeAgentCommand("po"))
    clock.advance(6)
    after = target.execute(WakeAgentCommand("po"))

    # Assert
    assert (first.step, inside.step, still_inside.step, after.step) == (SOCKET, None, None, BELL)
    assert len(messaging.lines) == 1
    assert doorbell.rung == [("po", line("w-1"))]
    assert {first.wake_id, inside.wake_id, still_inside.wake_id, after.wake_id} == {"w-1"}


def test_should_ring_the_bell_and_send_no_key_when_the_socket_refuses():
    # Arrange
    doorbell, tmux = FakeDoorbell(), FakeTmux()
    target = _handler(messaging=FakeMessaging(REFUSED_SOCKET), doorbell=doorbell, tmux=tmux)

    # Act
    result = target.execute(WakeAgentCommand("po"))

    # Assert
    assert (result.wake_id, result.step) == ("w-1", BELL)
    assert doorbell.rung == [("po", line("w-1"))]
    assert (tmux.typed, tmux.enters) == ([], 0)


def test_should_type_the_doorbell_when_the_socket_and_the_bell_cannot_be_sent():
    # Arrange
    tmux = FakeTmux()
    target = _handler(messaging=FakeMessaging(REFUSED_SOCKET), doorbell=FakeDoorbell(NO_BELL), tmux=tmux)

    # Act
    result = target.execute(WakeAgentCommand("po"))

    # Assert
    assert (result.wake_id, result.step) == ("w-1", KEYS)
    assert (tmux.typed, tmux.enters) == ([("@7", line("w-1"))], 1)


def test_should_type_the_line_then_press_enter_as_two_events_when_the_session_had_no_socket_report():
    # Arrange: the first PO session reports no messaging socket, so the wake falls to the keys rung.
    tmux = FakeTmux()
    target = _handler(socket=False, doorbell=FakeDoorbell(NO_BELL), tmux=tmux)

    # Act
    result = target.execute(WakeAgentCommand("po"))

    # Assert
    assert (result.wake_id, result.step) == ("w-1", KEYS)
    assert tmux.typed == [("@7", line("w-1"))]
    assert tmux.enters == 1


def test_should_type_the_keys_only_after_the_bell_stayed_unproven():
    # Arrange
    clock = Clock()
    doorbell, tmux = FakeDoorbell(), FakeTmux()
    target = _handler(socket=False, doorbell=doorbell, tmux=tmux, clock=clock)

    # Act
    bell = target.execute(WakeAgentCommand("po"))
    clock.advance(11)
    keys = target.execute(WakeAgentCommand("po"))

    # Assert
    assert (bell.step, keys.step) == (BELL, KEYS)
    assert (bell.wake_id, keys.wake_id) == ("w-1", "w-1")
    assert (tmux.typed, tmux.enters) == ([("@7", line("w-1"))], 1)


@pytest.mark.parametrize("case", ["recent-key", "scroll-mode", "draft", "unreadable-pane"])
def test_should_type_nothing_when_the_quiet_guard_blocks_the_keys(case):
    # Arrange
    clock = Clock()
    doorbell = FakeDoorbell()
    tmux = FakeTmux(
        activity=NOW - timedelta(seconds=30) if case == "recent-key" else None,
        mode=case == "scroll-mode",
        prompt={"draft": "❯ half a question", "unreadable-pane": "no prompt here"}.get(case, "❯ "),
    )
    target = _handler(socket=False, doorbell=doorbell, tmux=tmux, clock=clock)

    # Act
    first = target.execute(WakeAgentCommand("po"))
    clock.advance(11)
    second = target.execute(WakeAgentCommand("po"))

    # Assert
    assert (first.step, second.step) == (BELL, None)
    assert doorbell.rung == [("po", line("w-1"))]
    assert (tmux.typed, tmux.enters) == ([], 0)


def test_should_write_one_deaf_session_problem_when_the_dm_bell_stays_unproven_for_deaf_wake_min():
    # Arrange
    clock, health = Clock(), FakeHealth()
    target = _handler(
        messaging=FakeMessaging(REFUSED_SOCKET),
        doorbell=FakeDoorbell(),
        tmux=FakeTmux(prompt="❯ half a question"),
        clock=clock,
        health=health,
    )

    # Act
    target.execute(WakeAgentCommand("po"))
    clock.advance(11)
    target.execute(WakeAgentCommand("po"))
    clock.advance(600)
    target.execute(WakeAgentCommand("po"))
    target.execute(WakeAgentCommand("po"))

    # Assert
    assert health.added == ["deaf-session:po"]
    problem = health.open["deaf-session:po"]
    assert problem.message == "po is idle; its wake none is still unproven after 10 minutes"


def test_should_clear_the_deaf_session_problem_when_a_wake_is_proven():
    # Arrange
    clock, health = Clock(), FakeHealth()
    records = _records()
    target = _handler(
        messaging=FakeMessaging(REFUSED_SOCKET),
        doorbell=FakeDoorbell(),
        tmux=FakeTmux(prompt="❯ half a question"),
        records=records,
        clock=clock,
        health=health,
    )
    target.execute(WakeAgentCommand("po"))
    clock.advance(611)
    target.execute(WakeAgentCommand("po"))

    # Act
    _ack(records, *records.records(inbox_log("po")))
    target.execute(WakeAgentCommand("po"))

    # Assert
    assert health.removed == ["deaf-session:po"]
    assert health.open == {}


def test_should_log_reached_no_rung_once_per_wake_when_the_keys_rung_stays_shut(caplog):
    # Arrange
    clock = Clock()
    target = _handler(
        messaging=FakeMessaging(REFUSED_SOCKET),
        doorbell=FakeDoorbell(),
        tmux=FakeTmux(prompt="❯ half a question"),
        clock=clock,
    )

    # Act
    with caplog.at_level(logging.WARNING):
        target.execute(WakeAgentCommand("po"))
        for _ in range(4):
            clock.advance(11)
            target.execute(WakeAgentCommand("po"))

    # Assert
    assert caplog.text.count("wake w-1 reached no rung") == 1


def test_should_keep_the_deaf_clock_when_the_last_rung_starts_the_wake_again():
    # Arrange
    clock, health = Clock(), FakeHealth()
    target = _handler(
        socket=False,
        doorbell=FakeDoorbell(NO_BELL),
        tmux=FakeTmux(),
        clock=clock,
        health=health,
    )

    # Act
    target.execute(WakeAgentCommand("po"))
    clock.advance(11)
    target.execute(WakeAgentCommand("po"))
    clock.advance(360)
    target.execute(WakeAgentCommand("po"))
    clock.advance(240)
    target.execute(WakeAgentCommand("po"))

    # Assert
    assert health.added == ["deaf-session:po"]


def test_should_clear_the_deaf_clock_when_other_items_wait():
    # Arrange: the full ladder lands last and starts again, so the old clock lives in `_started`.
    clock, health = Clock(), FakeHealth()
    records = _records()
    target = _handler(
        socket=False,
        doorbell=FakeDoorbell(NO_BELL),
        tmux=FakeTmux(),
        records=records,
        clock=clock,
        health=health,
    )
    target.execute(WakeAgentCommand("po"))
    clock.advance(11)
    target.execute(WakeAgentCommand("po"))

    # Act: other work arrives before the next rung.
    records.append(
        inbox_log("po"),
        Record.create("architect", "inbox.item", "architect:inbox:item-9", {**ITEM}, NOW),
    )
    clock.advance(600)
    target.execute(WakeAgentCommand("po"))

    # Assert
    assert health.added == []


def test_should_clear_the_deaf_report_when_other_items_wait():
    # Arrange: the bell landed and the keys stay shut, so the state and the one report survive.
    clock, health = Clock(), FakeHealth()
    records = _records()
    target = _handler(
        messaging=FakeMessaging(REFUSED_SOCKET),
        doorbell=FakeDoorbell(),
        tmux=FakeTmux(prompt="❯ half a question"),
        records=records,
        clock=clock,
        health=health,
    )
    target.execute(WakeAgentCommand("po"))
    clock.advance(601)
    target.execute(WakeAgentCommand("po"))

    # Act
    records.append(
        inbox_log("po"),
        Record.create("architect", "inbox.item", "architect:inbox:item-9", {**ITEM}, NOW),
    )
    target.execute(WakeAgentCommand("po"))
    cleared = dict(health.open)
    clock.advance(600)
    target.execute(WakeAgentCommand("po"))

    # Assert
    assert cleared == {}
    assert health.added == ["deaf-session:po", "deaf-session:po"]


def test_should_clear_the_deaf_session_problem_when_nothing_waits():
    # Arrange
    health = FakeHealth()
    health.add("deaf-session:po", "po is idle", NOW)
    records = _records()
    target = _handler(records=records, health=health)
    _ack(records, *records.records(inbox_log("po")))

    # Act
    target.execute(WakeAgentCommand("po"))

    # Assert
    assert health.open == {}


def test_should_name_the_last_proven_wake_when_a_later_wake_goes_deaf():
    # Arrange
    clock, health = Clock(), FakeHealth()
    records = _records()
    target = _handler(records=records, clock=clock, health=health)
    target.execute(WakeAgentCommand("po"))
    _ack(records, *records.records(inbox_log("po")))
    target.execute(WakeAgentCommand("po"))
    records.append(
        inbox_log("po"),
        Record.create("architect", "inbox.item", "architect:inbox:item-9", {**ITEM}, NOW),
    )
    target.execute(WakeAgentCommand("po"))

    # Act
    clock.advance(600)
    target.execute(WakeAgentCommand("po"))

    # Assert
    assert health.added == ["deaf-session:po"]
    assert (
        health.open["deaf-session:po"].message
        == "po is idle; its wake w-1 is still unproven after 10 minutes"
    )


def test_should_keep_the_deaf_key_when_the_session_is_blocked():
    # Arrange: a blocked session is the stuck condition; only its key disappearance would reset
    # the restart count in `RestartOnSignalUseCase`.
    health = FakeHealth()
    health.add("deaf-session:po", "po is idle", NOW)
    target = _handler(agents=FakeAgents("blocked"), health=health)

    # Act
    target.execute(WakeAgentCommand("po"))

    # Assert
    assert "deaf-session:po" in health.open
    assert health.removed == []


def test_should_keep_the_deaf_session_problem_when_the_session_waits_on_a_prompt():
    # Arrange: a blocked or waiting status is the stuck condition, not a recovery.
    health = FakeHealth()
    health.add("deaf-session:po", "po is idle", NOW)
    target = _handler(agents=FakeAgents("waiting"), health=health)

    # Act
    target.execute(WakeAgentCommand("po"))

    # Assert
    assert "deaf-session:po" in health.open
    assert health.removed == []


def test_should_clear_the_deaf_session_problem_when_the_session_ended():
    # Arrange
    health = FakeHealth()
    health.add("deaf-session:po", "po is idle", NOW)
    target = _handler(sessions=[], health=health)

    # Act
    target.execute(WakeAgentCommand("po"))

    # Assert
    assert health.open == {}


def test_should_write_one_deaf_session_problem_when_no_rung_ever_lands(caplog):
    # Arrange
    clock, health = Clock(), FakeHealth()
    target = _handler(
        socket=False,
        doorbell=FakeDoorbell(NO_BELL),
        tmux=FakeTmux(prompt="❯ half a question"),
        clock=clock,
        health=health,
    )

    # Act
    with caplog.at_level(logging.WARNING):
        target.execute(WakeAgentCommand("po"))
        for _ in range(3):
            clock.advance(120)
            target.execute(WakeAgentCommand("po"))
        clock.advance(240)
        target.execute(WakeAgentCommand("po"))

    # Assert
    assert health.added == ["deaf-session:po"]
    assert caplog.text.count("reached no rung") == 1


def test_should_report_again_when_a_new_item_set_replaces_a_cleared_deaf_cycle():
    # Arrange: set A fails every rung, reports, and the runner clears the key.
    clock, health = Clock(), FakeHealth()
    records = _records()
    target = _handler(
        socket=False,
        doorbell=FakeDoorbell(NO_BELL),
        tmux=FakeTmux(prompt="❯ half a question"),
        records=records,
        clock=clock,
        health=health,
    )
    target.execute(WakeAgentCommand("po"))
    clock.advance(600)
    target.execute(WakeAgentCommand("po"))
    health.remove("deaf-session:po")

    # Act: set B arrives and stays unproven past `deaf_wake_min`.
    records.append(
        inbox_log("po"),
        Record.create("architect", "inbox.item", "architect:inbox:item-9", {**ITEM}, NOW),
    )
    target.execute(WakeAgentCommand("po"))
    clock.advance(600)
    target.execute(WakeAgentCommand("po"))

    # Assert
    assert health.added == ["deaf-session:po", "deaf-session:po"]
    assert "deaf-session:po" in health.open


def test_should_rebuild_the_deaf_problem_when_the_key_is_cleared_for_the_same_items():
    # Arrange: the runner's recovery clears the key while the same wake stays unproven.
    clock, health = Clock(), FakeHealth()
    target = _handler(
        socket=False,
        doorbell=FakeDoorbell(NO_BELL),
        tmux=FakeTmux(prompt="❯ half a question"),
        clock=clock,
        health=health,
    )
    target.execute(WakeAgentCommand("po"))
    clock.advance(600)
    target.execute(WakeAgentCommand("po"))
    health.remove("deaf-session:po")

    # Act
    clock.advance(600)
    target.execute(WakeAgentCommand("po"))

    # Assert
    assert health.added == ["deaf-session:po", "deaf-session:po"]


def test_should_not_write_a_second_problem_when_the_health_read_faults():
    # Arrange: the problem is open and the one-report guard is set.
    clock, health = Clock(), FakeHealth()
    target = _handler(
        socket=False,
        doorbell=FakeDoorbell(NO_BELL),
        tmux=FakeTmux(prompt="❯ half a question"),
        clock=clock,
        health=health,
    )
    target.execute(WakeAgentCommand("po"))
    clock.advance(600)
    target.execute(WakeAgentCommand("po"))
    health.problems_error = OSError("health did not read")

    # Act
    clock.advance(600)
    target.execute(WakeAgentCommand("po"))

    # Assert
    assert health.added == ["deaf-session:po"]


def test_should_not_write_a_second_problem_when_the_health_read_raises_a_value_error():
    # Arrange
    clock, health = Clock(), FakeHealth()
    target = _handler(
        socket=False,
        doorbell=FakeDoorbell(NO_BELL),
        tmux=FakeTmux(prompt="❯ half a question"),
        clock=clock,
        health=health,
    )
    target.execute(WakeAgentCommand("po"))
    clock.advance(600)
    target.execute(WakeAgentCommand("po"))
    health.problems_error = ValueError("health.json is not JSON")

    # Act
    clock.advance(600)
    target.execute(WakeAgentCommand("po"))

    # Assert
    assert health.added == ["deaf-session:po"]


def test_should_keep_the_deaf_session_problem_when_the_agent_status_is_unknown():
    # Arrange
    health = FakeHealth()
    health.add("deaf-session:po", "po is idle", NOW)
    target = _handler(agents=FakeAgents(None), health=health)

    # Act
    target.execute(WakeAgentCommand("po"))

    # Assert
    assert health.open != {}
    assert health.removed == []


def test_should_type_nothing_when_the_agent_is_held():
    # Arrange
    tmux = FakeTmux()
    control = {"paused": False, "holds": ["po"], "updated_at": "2026-11-02T09:00:00Z"}
    target = _handler(socket=False, doorbell=FakeDoorbell(NO_BELL), tmux=tmux, control=control)

    # Act
    result = target.execute(WakeAgentCommand("po"))

    # Assert
    assert result.step is None
    assert (tmux.typed, tmux.enters) == ([], 0)


def test_should_let_the_keys_go_when_the_last_human_key_was_five_minutes_ago():
    # Arrange
    tmux = FakeTmux(activity=NOW - timedelta(minutes=5))
    target = _handler(socket=False, doorbell=FakeDoorbell(NO_BELL), tmux=tmux)

    # Act
    result = target.execute(WakeAgentCommand("po"))

    # Assert
    assert result.step == KEYS
    assert (tmux.typed, tmux.enters) == ([("@7", line("w-1"))], 1)


@pytest.mark.parametrize("status", ["busy", "waiting", "blocked", None])
def test_should_send_nothing_when_the_agent_is_not_idle(status):
    # Arrange
    messaging, doorbell, tmux = FakeMessaging(), FakeDoorbell(), FakeTmux()
    target = _handler(agents=FakeAgents(status), messaging=messaging, doorbell=doorbell, tmux=tmux)

    # Act
    result = target.execute(WakeAgentCommand("po"))

    # Assert
    assert (result.wake_id, result.step) == (None, None)
    assert (messaging.lines, doorbell.rung, tmux.typed, tmux.enters) == ([], [], [], 0)


def test_should_send_nothing_when_the_agent_list_fails():
    # Arrange
    agents = FakeAgents("idle")
    agents.error = FactoryError(ErrorCode.UNKNOWN, "claude agents broke")
    messaging, doorbell = FakeMessaging(), FakeDoorbell()
    target = _handler(agents=agents, messaging=messaging, doorbell=doorbell)

    # Act
    result = target.execute(WakeAgentCommand("po"))

    # Assert
    assert result.step is None
    assert (messaging.lines, doorbell.rung) == ([], [])


def test_should_send_nothing_when_the_config_pin_does_not_load():
    # Arrange
    config = FakeConfig()
    config.error = FactoryError(ErrorCode.CONFIG_MISSING, "factory.toml is missing")
    messaging, doorbell = FakeMessaging(), FakeDoorbell()
    target = _handler(config=config, messaging=messaging, doorbell=doorbell)

    # Act
    result = target.execute(WakeAgentCommand("po"))

    # Assert
    assert (result.wake_id, result.step) == (None, None)
    assert (messaging.lines, doorbell.rung) == ([], [])


def test_should_wake_when_another_live_agent_is_listed_first():
    # Arrange
    another = AgentStatus("other-session", "Zhongli", 2002, "busy")
    messaging = FakeMessaging()
    target = _handler(agents=FakeAgents("idle", before=[another]), messaging=messaging)

    # Act
    result = target.execute(WakeAgentCommand("po"))

    # Assert
    assert result.step == SOCKET
    assert len(messaging.lines) == 1


def test_should_not_take_another_agents_busy_status_as_proof():
    # Arrange
    clock = Clock()
    another = AgentStatus("other-session", "Zhongli", 2002, "busy")
    doorbell = FakeDoorbell()
    target = _handler(agents=FakeAgents("idle", before=[another]), doorbell=doorbell, clock=clock)

    # Act
    first = target.execute(WakeAgentCommand("po"))
    clock.advance(11)
    second = target.execute(WakeAgentCommand("po"))

    # Assert
    assert (first.step, second.step) == (SOCKET, BELL)
    assert doorbell.rung == [("po", line("w-1"))]


def test_should_send_nothing_when_the_factory_is_paused_and_the_item_is_work():
    # Arrange
    messaging, doorbell = FakeMessaging(), FakeDoorbell()
    control = {"paused": True, "holds": [], "updated_at": "2026-11-02T09:00:00Z"}
    target = _handler(
        messaging=messaging, doorbell=doorbell, records=_records(kinds=("help",)), control=control
    )

    # Act
    result = target.execute(WakeAgentCommand("po"))

    # Assert
    assert result.step is None
    assert (messaging.lines, doorbell.rung) == ([], [])


def test_should_ring_when_the_factory_is_paused_and_one_unacked_item_is_a_notice():
    # Arrange
    messaging = FakeMessaging()
    control = {"paused": True, "holds": [], "updated_at": "2026-11-02T09:00:00Z"}
    target = _handler(messaging=messaging, records=_records(kinds=("help", "notice")), control=control)

    # Act
    result = target.execute(WakeAgentCommand("po"))

    # Assert
    assert result.step == SOCKET
    assert len(messaging.lines) == 1


def test_should_wake_when_control_json_holds_no_object():
    # Arrange
    messaging = FakeMessaging()
    target = _handler(messaging=messaging, control=[])

    # Act
    result = target.execute(WakeAgentCommand("po"))

    # Assert
    assert result.step == SOCKET
    assert len(messaging.lines) == 1


def test_should_send_nothing_when_nothing_waits():
    # Arrange
    messaging, doorbell, tmux = FakeMessaging(), FakeDoorbell(), FakeTmux()
    target = _handler(messaging=messaging, doorbell=doorbell, tmux=tmux, records=FakeRecords())

    # Act
    result = target.execute(WakeAgentCommand("po"))

    # Assert
    assert (result.wake_id, result.step) == (None, None)
    assert (messaging.lines, doorbell.rung, tmux.typed, tmux.enters) == ([], [], [], 0)


def test_should_wake_when_control_json_cannot_be_read():
    # Arrange
    messaging = FakeMessaging()
    snapshots = FakeSnapshots(error=ValueError("Expecting value"))
    target = _handler(messaging=messaging, snapshots=snapshots)

    # Act
    result = target.execute(WakeAgentCommand("po"))

    # Assert
    assert result.step == SOCKET
    assert len(messaging.lines) == 1


def test_should_type_nothing_when_a_tmux_read_raises():
    # Arrange
    clock = Clock()
    doorbell = FakeDoorbell()
    target = _handler(socket=False, doorbell=doorbell, tmux=UnreadableTmux(), clock=clock)

    # Act
    first = target.execute(WakeAgentCommand("po"))
    clock.advance(11)
    second = target.execute(WakeAgentCommand("po"))

    # Assert
    assert (first.step, second.step) == (BELL, None)
    assert doorbell.rung == [("po", line("w-1"))]


def test_should_send_nothing_when_the_agent_has_no_session():
    # Arrange
    messaging, doorbell = FakeMessaging(), FakeDoorbell()
    target = _handler(messaging=messaging, doorbell=doorbell, sessions=[])

    # Act
    result = target.execute(WakeAgentCommand("po"))

    # Assert
    assert result.step is None
    assert (messaging.lines, doorbell.rung) == ([], [])


def test_should_stop_the_ladder_when_an_item_is_acked_between_calls():
    # Arrange
    clock = Clock()
    records = _records()
    doorbell, tmux = FakeDoorbell(), FakeTmux()
    target = _handler(records=records, doorbell=doorbell, tmux=tmux, clock=clock)
    target.execute(WakeAgentCommand("po"))
    _ack(records, *records.records(inbox_log("po")))

    # Act
    clock.advance(11)
    after = target.execute(WakeAgentCommand("po"))

    # Assert
    assert (after.wake_id, after.step) == ("w-1", None)
    assert (doorbell.rung, tmux.typed, tmux.enters) == ([], [], 0)


def test_should_stop_the_ladder_and_start_again_when_the_agent_was_busy():
    # Arrange
    clock = Clock()
    messaging, doorbell = FakeMessaging(), FakeDoorbell()
    target = _handler(
        agents=FakeAgents("idle", "busy", "idle"), messaging=messaging, doorbell=doorbell, clock=clock
    )
    target.execute(WakeAgentCommand("po"))

    # Act
    clock.advance(11)
    busy = target.execute(WakeAgentCommand("po"))
    clock.advance(19)
    again = target.execute(WakeAgentCommand("po"))

    # Assert
    assert (busy.wake_id, busy.step) == ("w-1", None)
    assert (again.wake_id, again.step) == ("w-2", SOCKET)
    assert len(messaging.lines) == 2
    assert doorbell.rung == []


def test_should_clear_the_wake_after_its_last_rung_stays_unproven():
    # Arrange
    clock = Clock()
    target = _handler(messaging=FakeMessaging(), doorbell=FakeDoorbell(), tmux=FakeTmux(), clock=clock)

    # Act
    results = [target.execute(WakeAgentCommand("po"))]
    for _ in range(4):
        clock.advance(11)
        results.append(target.execute(WakeAgentCommand("po")))

    # Assert
    assert [result.step for result in results] == [SOCKET, BELL, KEYS, None, SOCKET]
    assert [result.wake_id for result in results] == ["w-1", "w-1", "w-1", "w-1", "w-2"]


def test_should_reset_the_wake_when_the_unacked_item_set_changes():
    # Arrange
    clock = Clock()
    records = _records()
    messaging = FakeMessaging()
    target = _handler(records=records, messaging=messaging, clock=clock)
    target.execute(WakeAgentCommand("po"))

    # Act
    records.append(
        inbox_log("po"),
        Record.create("architect", "inbox.item", "architect:inbox:item-2", ITEM, NOW),
    )
    clock.advance(11)
    result = target.execute(WakeAgentCommand("po"))

    # Assert
    assert (result.wake_id, result.step) == ("w-2", SOCKET)
    assert len(messaging.lines) == 2


def test_should_send_the_session_token_with_the_socket_line_when_the_session_reported_one():
    # Arrange
    messaging = FakeMessaging()
    target = _handler(messaging=messaging, token="tok-1")

    # Act
    target.execute(WakeAgentCommand("po"))

    # Assert
    assert messaging.tokens == ["tok-1"]


def test_should_send_the_carried_line_on_the_socket_when_a_compaction_wake_runs():
    # Arrange
    messaging, doorbell = FakeMessaging(), FakeDoorbell()
    target = _handler(messaging=messaging, doorbell=doorbell)
    message = checkpoint_message()

    # Act
    result = target.execute(WakeAgentCommand("po", message=message))

    # Assert
    assert (result.wake_id, result.step) == ("w-1", SOCKET)
    [(path, body)] = messaging.lines
    assert path == SOCKET_PATH
    assert json.loads(body) == {
        "type": "user",
        "message": {"role": "user", "content": f"[factory-wake id=w-1] {message}"},
    }
    assert doorbell.rung == []


def test_should_ring_the_bell_with_the_carried_line_when_the_socket_refuses():
    # Arrange
    doorbell = FakeDoorbell()
    target = _handler(messaging=FakeMessaging(REFUSED_SOCKET), doorbell=doorbell)

    # Act
    result = target.execute(WakeAgentCommand("po", message=checkpoint_message()))

    # Assert
    assert result.step == BELL
    assert doorbell.rung == [("po", f"[factory-wake id=w-1] {checkpoint_message()}")]


def test_should_type_the_carried_line_when_only_the_keys_are_open():
    # Arrange
    tmux = FakeTmux()
    target = _handler(messaging=FakeMessaging(REFUSED_SOCKET), doorbell=FakeDoorbell(NO_BELL), tmux=tmux)

    # Act
    result = target.execute(WakeAgentCommand("po", message=checkpoint_message()))

    # Assert
    assert result.step == KEYS
    assert (tmux.typed, tmux.enters) == (
        [("@7", f"[factory-wake id=w-1] {checkpoint_message()}")],
        1,
    )


def test_should_send_no_carried_line_when_the_session_is_busy():
    # Arrange
    messaging = FakeMessaging()
    target = _handler(agents=FakeAgents("busy"), messaging=messaging)

    # Act
    result = target.execute(WakeAgentCommand("po", message=checkpoint_message()))

    # Assert
    assert (result.step, messaging.lines) == (None, [])


def test_should_send_no_carried_line_when_the_factory_is_paused():
    # Arrange
    messaging = FakeMessaging()
    target = _handler(messaging=messaging, control={"paused": True})

    # Act
    result = target.execute(WakeAgentCommand("po", message=checkpoint_message()))

    # Assert
    assert (result.step, messaging.lines) == (None, [])


def test_should_send_the_carried_line_again_when_the_caller_asks_a_second_time():
    # Arrange
    messaging = FakeMessaging()
    target = _handler(messaging=messaging)

    # Act
    first = target.execute(WakeAgentCommand("po", message=checkpoint_message()))
    second = target.execute(WakeAgentCommand("po", message=checkpoint_message()))

    # Assert
    assert (first.step, second.step) == (SOCKET, SOCKET)
    assert len(messaging.lines) == 2
