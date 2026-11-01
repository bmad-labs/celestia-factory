import pytest

from celestia.modules.guarding.models.requests.report_message_sent_request import (
    ReportMessageSentRequest,
)
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

SESSION = "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5"
SEND = {
    "session_id": SESSION,
    "tool_name": "SendMessage",
    "tool_input": {"to": "Neuvillette", "message": "PR 42 is ready"},
}


def test_should_read_the_receiver_and_the_text_when_the_send_was_delivered():
    # Arrange
    target = ReportMessageSentRequest.from_hook_input

    # Act
    request = target(SEND)

    # Assert
    assert request == ReportMessageSentRequest(SESSION, "Neuvillette", "PR 42 is ready")


def test_should_answer_none_when_the_tool_is_not_send_message():
    # Arrange
    target = ReportMessageSentRequest.from_hook_input

    # Act
    request = target(SEND | {"tool_name": "Read", "tool_input": {"file_path": "README.md"}})

    # Assert
    assert request is None


@pytest.mark.parametrize(
    ("change", "named"),
    [
        ({"session_id": None}, "session_id"),
        ({"tool_input": {"message": "hello"}}, "to"),
        ({"tool_input": {"to": "Neuvillette"}}, "text"),
        ({"tool_input": "not an object"}, "to, text"),
    ],
)
def test_should_name_the_missing_field_when_the_send_is_incomplete(change, named):
    # Arrange
    hook_input = SEND | change

    # Act
    act = lambda: ReportMessageSentRequest.from_hook_input(hook_input)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert named in raised.value.message
