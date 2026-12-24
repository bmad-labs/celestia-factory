from datetime import datetime

from celestia.shared.domain.entities.login_session import LoginSession
from celestia.shared.domain.enums.login_state import LoginState


def login_state(logged_in: bool, session: LoginSession | None, now: datetime) -> LoginState:
    """The state the login protocol answers (FR-39, AD-25).

    A logged-in Claude Code wins: the pending child is done whatever its deadline says. A pending login
    past its deadline is expired, and no login at all is `none`.
    """
    if logged_in:
        return LoginState.VERIFIED
    if session is None:
        return LoginState.NONE
    if session.expired(now):
        return LoginState.EXPIRED
    return LoginState.PENDING
