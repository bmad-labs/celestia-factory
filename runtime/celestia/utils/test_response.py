from celestia.utils.error_codes import ErrorCode
from celestia.utils.response import Response


def test_should_include_data_when_response_is_ok():
    # Arrange
    target = Response.ok("Done", {"count": 1})

    # Act
    result = target.to_dict()

    # Assert
    assert result == {"status": "ok", "code": "CF000", "message": "Done", "data": {"count": 1}}
    assert target.exit_code == 0


def test_should_omit_data_and_use_design_message_when_failure_has_no_message():
    # Arrange
    target = Response.failure(ErrorCode.LOCK_TIMEOUT)

    # Act
    result = target.to_dict()

    # Assert
    assert result == {
        "status": "failed",
        "code": "CF301",
        "message": "The record file is busy; call again with the same request id",
    }
    assert target.exit_code == 1


def test_should_use_given_message_when_failure_has_a_message():
    # Arrange
    message = "budget_usd_per_day is empty; set it in factory.toml"

    # Act
    target = Response.failure(ErrorCode.CONFIG_MISSING, message)

    # Assert
    assert target.to_dict() == {"status": "refused", "code": "CF604", "message": message}
    assert target.exit_code == 3
