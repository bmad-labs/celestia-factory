from celestia.utils.error_codes import ErrorCode
from celestia.utils.factory_error import FactoryError


def test_should_carry_the_design_message_when_no_message_is_given():
    # Arrange
    error_code = ErrorCode.LOCK_TIMEOUT

    # Act
    target = FactoryError(error_code)

    # Assert
    assert target.error_code is ErrorCode.LOCK_TIMEOUT
    assert target.message == "The record file is busy; call again with the same request id"
    assert str(target) == target.message


def test_should_carry_the_given_message_when_one_is_given():
    # Arrange
    message = "session.started model: '' should be non-empty"

    # Act
    target = FactoryError(ErrorCode.INPUT_INVALID, message)

    # Assert
    assert target.message == message
