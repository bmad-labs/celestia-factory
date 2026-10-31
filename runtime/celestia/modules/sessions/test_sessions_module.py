from celestia.modules.sessions.models.requests.refresh_sessions_request import RefreshSessionsRequest
from celestia.modules.sessions.sessions_module import timer_entries


class FakeUseCase:
    """Records each request; a tick entry calls `execute` with no field."""

    def __init__(self):
        self.requests = []

    def execute(self, request):
        self.requests.append(request)
        return "tick"


def test_should_hold_one_named_tick_entry_that_runs_the_refresh_when_the_module_is_read():
    # Arrange
    use_case = FakeUseCase()
    target = timer_entries

    # Act
    entries = target(use_case)

    # Assert
    assert list(entries) == ["tick"]
    assert list(entries["tick"]) == ["sessions.refresh-status"]


def test_should_refresh_every_session_when_the_tick_entry_runs():
    # Arrange
    use_case = FakeUseCase()
    [run] = timer_entries(use_case)["tick"].values()

    # Act
    result = run()

    # Assert
    assert result == "tick"
    assert use_case.requests == [RefreshSessionsRequest()]
