from datetime import UTC, datetime, timedelta

from celestia.modules.clocks.models.requests.rewake_inboxes_request import RewakeInboxesRequest
from celestia.modules.clocks.usecases.rewake_inboxes_usecase import RewakeInboxesUseCase
from celestia.modules.sessions.commands.wake_agent_command import WakeAgentCommand
from celestia.modules.sessions.usecases.fakes import FakeRecords, FakeRegistry
from celestia.shared.domain.constants.timings import INBOX_REWAKE_AGE
from celestia.shared.domain.entities.fakes import make_session
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.enums.session_status import SessionStatus
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"


class FakeBus:
    """Collects each command; a command in `refused` raises `CF999` instead, `crashing` a `ValueError`."""

    def __init__(self, refused=(), crashing=()):
        self.refused = set(refused)
        self.crashing = set(crashing)
        self.commands = []

    def execute(self, command):
        if command.agent_id in self.crashing:
            raise ValueError("the wake broke in a way the bus did not expect")
        if command.agent_id in self.refused:
            raise FactoryError(ErrorCode.UNKNOWN, "the wake broke")
        self.commands.append(command)


def _session(agent_id="po", status=SessionStatus.IDLE, pid=1001):
    role = Role.PO if agent_id == "po" else Role.ARCHITECT
    return make_session(agent_id, role, SESSION, pid, status=status)


def _item(records, agent_id, age=timedelta(seconds=10), request_id="item-1"):
    fields = {
        "to": agent_id,
        "item": "help",
        "ref": "0199a6f0-0100-7000-8000-000000000100",
        "summary": "A question waits.",
    }
    record = Record.create("architect", "inbox.item", f"architect:inbox:{request_id}", fields, NOW - age)
    return records.append(inbox_log(agent_id), record)


def _use_case(sessions, records, bus):
    return RewakeInboxesUseCase(FakeRegistry(sessions), records, bus, lambda: NOW)


def test_should_wake_an_idle_agent_when_its_item_waited_longer_than_a_tick():
    # Arrange
    records, bus = FakeRecords(), FakeBus()
    _item(records, "po")
    target = _use_case([_session()], records, bus)

    # Act
    result = target.execute(RewakeInboxesRequest())

    # Assert
    assert result.to_data() == {"woken": ["po"]}
    assert bus.commands == [WakeAgentCommand("po")]


def test_should_wake_nothing_when_the_item_is_younger_than_a_tick():
    # Arrange
    records, bus = FakeRecords(), FakeBus()
    _item(records, "po", age=INBOX_REWAKE_AGE - timedelta(seconds=1))
    target = _use_case([_session()], records, bus)

    # Act
    result = target.execute(RewakeInboxesRequest())

    # Assert
    assert (result.woken, bus.commands) == ((), [])


def test_should_wake_an_agent_when_its_item_is_one_tick_old():
    # Arrange
    records, bus = FakeRecords(), FakeBus()
    _item(records, "po", age=INBOX_REWAKE_AGE)
    target = _use_case([_session()], records, bus)

    # Act
    target.execute(RewakeInboxesRequest())

    # Assert
    assert bus.commands == [WakeAgentCommand("po")]


def test_should_wake_nothing_when_the_agent_is_busy():
    # Arrange
    records, bus = FakeRecords(), FakeBus()
    _item(records, "po")
    target = _use_case([_session(status=SessionStatus.BUSY)], records, bus)

    # Act
    result = target.execute(RewakeInboxesRequest())

    # Assert
    assert (result.woken, bus.commands) == ((), [])


def test_should_wake_nothing_when_the_item_was_acked():
    # Arrange
    records, bus = FakeRecords(), FakeBus()
    item = _item(records, "po")
    records.append(
        inbox_log("po"),
        Record.create("po", "inbox.acked", f"po:inbox-ack:{item.id}", {"items": [item.id]}, NOW),
    )
    target = _use_case([_session()], records, bus)

    # Act
    result = target.execute(RewakeInboxesRequest())

    # Assert
    assert (result.woken, bus.commands) == ((), [])


def test_should_wake_nothing_when_a_waiting_record_carries_no_date():
    # Arrange
    records, bus = FakeRecords(), FakeBus()
    records.append(
        inbox_log("po"),
        Record.from_dict(
            {
                "id": "01a19217-fb87-762d-88c5-0a732c70615c",
                "time": 5,
                "agent": "architect",
                "kind": "inbox.item",
                "request_id": "architect:inbox:item-1",
                "to": "po",
                "item": "help",
                "ref": "0199a6f0-0100-7000-8000-000000000100",
                "summary": "A question waits.",
            }
        ),
    )
    target = _use_case([_session()], records, bus)

    # Act
    result = target.execute(RewakeInboxesRequest())

    # Assert
    assert (result.woken, bus.commands) == ((), [])


def test_should_wake_nothing_when_the_inbox_is_empty():
    # Arrange
    records, bus = FakeRecords(), FakeBus()
    target = _use_case([_session()], records, bus)

    # Act
    result = target.execute(RewakeInboxesRequest())

    # Assert
    assert (result.woken, bus.commands) == ((), [])


def test_should_wake_every_idle_agent_in_registry_order():
    # Arrange
    records, bus = FakeRecords(), FakeBus()
    _item(records, "po", request_id="po-1")
    _item(records, "architect", request_id="architect-1")
    target = _use_case([_session(), _session("architect", pid=1002)], records, bus)

    # Act
    result = target.execute(RewakeInboxesRequest())

    # Assert
    assert result.woken == ("po", "architect")
    assert bus.commands == [WakeAgentCommand("po"), WakeAgentCommand("architect")]


def test_should_keep_waking_the_other_agents_when_one_wake_fails():
    # Arrange
    records, bus = FakeRecords(), FakeBus(refused={"po"})
    _item(records, "po", request_id="po-1")
    _item(records, "architect", request_id="architect-1")
    target = _use_case([_session(), _session("architect", pid=1002)], records, bus)

    # Act
    result = target.execute(RewakeInboxesRequest())

    # Assert
    assert (result.woken, bus.commands) == (("architect",), [WakeAgentCommand("architect")])


def test_should_keep_waking_the_other_agents_when_one_wake_raises_another_error():
    # Arrange
    records, bus = FakeRecords(), FakeBus(crashing={"po"})
    _item(records, "po", request_id="po-1")
    _item(records, "architect", request_id="architect-1")
    target = _use_case([_session(), _session("architect", pid=1002)], records, bus)

    # Act
    result = target.execute(RewakeInboxesRequest())

    # Assert
    assert (result.woken, bus.commands) == (("architect",), [WakeAgentCommand("architect")])


def test_should_read_a_time_without_an_offset_as_utc_when_the_item_is_judged():
    # Arrange
    records, bus = FakeRecords(), FakeBus()
    fields = {
        "to": "po",
        "item": "help",
        "ref": "0199a6f0-0100-7000-8000-000000000100",
        "summary": "A question waits.",
    }
    record = Record.create("architect", "inbox.item", "architect:inbox:naive", fields, NOW)
    naive = Record(record.id, "2026-11-02T08:59:55.000", record.agent, record.kind, record.request_id, fields)
    records.append(inbox_log("po"), naive)
    target = _use_case([_session()], records, bus)

    # Act
    result = target.execute(RewakeInboxesRequest())

    # Assert
    assert (result.woken, bus.commands) == (("po",), [WakeAgentCommand("po")])
