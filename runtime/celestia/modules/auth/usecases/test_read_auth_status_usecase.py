from celestia.modules.auth.usecases.fakes import FakeAuth
from celestia.modules.auth.usecases.read_auth_status_usecase import ReadAuthStatusUseCase
from celestia.shared.domain.enums.login_state import LoginState

PIN = "2.1.308"


def test_should_answer_verified_when_claude_code_reports_a_login():
    # Arrange
    target = ReadAuthStatusUseCase(FakeAuth(logged_in=True), PIN)

    # Act
    presenter = target.execute()

    # Assert
    assert presenter.state is LoginState.VERIFIED
    assert "url" not in presenter.to_data()


def test_should_answer_none_and_start_no_child_when_claude_code_reports_no_login():
    # Arrange
    auth = FakeAuth(logged_in=False)
    target = ReadAuthStatusUseCase(auth, PIN)

    # Act
    presenter = target.execute()

    # Assert
    assert presenter.state is LoginState.NONE
    assert auth.statuses == 1
    assert auth.pins == [PIN]
    assert auth.starts == 0
    assert "url" not in presenter.to_data()
