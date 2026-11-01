import pytest

from celestia.modules.observing.models.requests.record_sent_message_request import (
    RecordSentMessageRequest,
)
from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError

PARAMS = {
    "session_id": "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5",
    "to": "Neuvillette",
    "text": "Which seed user do you use?",
}


def test_should_hold_the_three_reported_fields_when_the_report_is_whole():
    # Arrange
    target = RecordSentMessageRequest.from_params

    # Act
    request = target(PARAMS)

    # Assert
    assert request == RecordSentMessageRequest(
        "6f1c2d3e-4a5b-4c6d-8e7f-90a1b2c3d4e5", "Neuvillette", "Which seed user do you use?"
    )


@pytest.mark.parametrize("field", ["session_id", "to", "text"])
def test_should_name_the_missing_field_when_the_report_leaves_one_out(field):
    # Arrange
    params = {name: value for name, value in PARAMS.items() if name != field}

    # Act
    act = lambda: RecordSentMessageRequest.from_params(params)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert raised.value.error_code is ErrorCode.INPUT_INVALID
    assert f"missing {field}" in raised.value.message


def test_should_refuse_a_field_that_is_not_text_when_the_hook_sends_a_number():
    # Arrange
    params = PARAMS | {"to": 3}

    # Act
    act = lambda: RecordSentMessageRequest.from_params(params)

    # Assert
    with pytest.raises(FactoryError) as raised:
        act()
    assert "missing to" in raised.value.message
