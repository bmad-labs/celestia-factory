from datetime import UTC, datetime, timedelta

import pytest

from celestia.shared.domain.entities.login_session import LoginSession
from celestia.shared.domain.enums.login_state import LoginState
from celestia.shared.domain.rules.login_state import login_state

NOW = datetime(2026, 11, 9, 9, 0, tzinfo=UTC)


def _session(deadline: datetime) -> LoginSession:
    return LoginSession("https://claude.com/cai/oauth/authorize?state=x", NOW, deadline)


@pytest.mark.parametrize(
    ("logged_in", "session", "expected"),
    [
        (True, None, LoginState.VERIFIED),
        (True, _session(NOW + timedelta(minutes=1)), LoginState.VERIFIED),
        (False, None, LoginState.NONE),
        (False, _session(NOW + timedelta(minutes=1)), LoginState.PENDING),
        (False, _session(NOW), LoginState.EXPIRED),
        (False, _session(NOW - timedelta(minutes=1)), LoginState.EXPIRED),
    ],
    ids=["logged-in", "logged-in-clears-pending", "none", "pending", "at-deadline", "past-deadline"],
)
def test_should_answer_the_login_state_when_a_login_is_read(logged_in, session, expected):
    # Arrange
    target = login_state

    # Act
    state = target(logged_in, session, NOW)

    # Assert
    assert state is expected
