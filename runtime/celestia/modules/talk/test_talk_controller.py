from datetime import UTC, datetime

import pytest

from celestia.modules.talk.talk_controller import TalkController
from celestia.modules.talk.usecases.fakes import FakeRecords
from celestia.modules.talk.usecases.read_inbox_usecase import ReadInboxUseCase
from celestia.shared.domain.entities.record import Record
from celestia.shared.domain.enums.role import Role
from celestia.shared.domain.rules.inbox import inbox_log
from celestia.shared.domain.types.caller import Caller
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError
from celestia.utils.response import Response

NOW = datetime(2026, 11, 2, 9, 0, tzinfo=UTC)
ITEM = {
    "to": "lab-1-dev",
    "item": "help-reply",
    "ref": "0199a6f0-0100-7000-8000-000000000100",
    "summary": "Sucrose answered your question about the test database.",
}


def _controller():
    return TalkController(ReadInboxUseCase(FakeRecords()))


def test_should_answer_the_items_and_ack_them_when_a_session_asks():
    # Arrange
    records = FakeRecords()
    item = Record.create("lab-1-validator", "inbox.item", "help-1", ITEM, NOW)
    records.append(inbox_log("lab-1-dev"), item)
    target = TalkController(ReadInboxUseCase(records))
    caller = Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")

    # Act
    response = target.agent_inbox(caller, {})

    # Assert
    assert response == Response.ok(
        "Done",
        {
            "items": [
                {
                    "id": item.id,
                    "time": item.time,
                    "item": "help-reply",
                    "ref": ITEM["ref"],
                    "summary": ITEM["summary"],
                }
            ]
        },
    )
    assert [record.kind for record in records.records(inbox_log("lab-1-dev"))] == [
        "inbox.item",
        "inbox.acked",
    ]


def test_should_refuse_with_cf207_when_the_caller_is_not_in_a_session():
    # Arrange
    target = _controller()
    caller = Caller()

    # Act
    act = lambda: target.agent_inbox(caller, {})

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.SESSION_NOT_FACTORY


def test_should_answer_nothing_waiting_when_the_inbox_is_empty():
    # Arrange
    target = _controller()
    caller = Caller("lab-1-dev", Role.DEV, "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5")

    # Act
    response = target.agent_inbox(caller, {})

    # Assert
    assert (response.message, response.data) == ("Nothing waiting", {"items": []})
