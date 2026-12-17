from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

from celestia.modules.auth import auth_module
from celestia.modules.auth.models.requests.login_request import LoginRequest
from celestia.modules.auth.usecases.fakes import FakeAuth
from celestia.modules.auth.usecases.login_coordinator import LoginCoordinator


class _Config:
    def load(self):
        return SimpleNamespace(factory=SimpleNamespace(claude_code_version="2.1.308", login_timeout_min=10))


def test_should_stop_a_login_past_its_deadline_when_the_tick_runs_the_expire_entry(tmp_path):
    # Arrange
    moment = [datetime(2026, 11, 9, 9, 0, tzinfo=UTC)]
    auth = FakeAuth(logged_in=False)
    login_file = tmp_path / "registry/login.json"
    login = LoginCoordinator(_Config(), auth, login_file, lambda: moment[0])
    login.execute(LoginRequest("start"))
    moment[0] += timedelta(minutes=10)
    target = auth_module.timer_entries(login)

    # Act
    target["tick"]["auth.expire-login"]()

    # Assert
    assert auth.child is not None
    assert auth.child.stops == 1
    assert not login_file.exists()
