from celestia.modules.clocks.clocks_module import timer_entries
from celestia.modules.clocks.models.requests.rewake_inboxes_request import RewakeInboxesRequest


class FakeUseCase:
    def __init__(self):
        self.requests = []

    def execute(self, request):
        self.requests.append(request)
        return "clock"


def test_should_hold_one_named_tick_entry_when_the_module_is_read():
    # Arrange
    target = timer_entries

    # Act
    entries = target(FakeUseCase())

    # Assert
    assert list(entries) == ["tick"]
    assert list(entries["tick"]) == ["clocks.rewake-inboxes"]


def test_should_rewake_the_inboxes_when_the_tick_entry_runs():
    # Arrange
    use_case = FakeUseCase()
    [run] = timer_entries(use_case)["tick"].values()

    # Act
    result = run()

    # Assert
    assert result == "clock"
    assert use_case.requests == [RewakeInboxesRequest()]
