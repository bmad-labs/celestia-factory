from celestia.modules.clocks.clocks_module import timer_entries
from celestia.modules.clocks.models.requests.advance_help_clocks_request import (
    AdvanceHelpClocksRequest,
)
from celestia.modules.clocks.models.requests.rewake_inboxes_request import RewakeInboxesRequest


class FakeUseCase:
    def __init__(self, answer):
        self.answer = answer
        self.requests = []

    def execute(self, request):
        self.requests.append(request)
        return self.answer


def test_should_hold_one_tick_entry_and_one_loop_entry_when_the_module_is_read():
    # Arrange
    target = timer_entries

    # Act
    entries = target(FakeUseCase("tick"), FakeUseCase("loop"))

    # Assert
    assert list(entries) == ["tick", "loop"]
    assert list(entries["tick"]) == ["clocks.rewake-inboxes"]
    assert list(entries["loop"]) == ["clocks.advance-help"]


def test_should_rewake_the_inboxes_when_the_tick_entry_runs():
    # Arrange
    use_case = FakeUseCase("tick")
    [run] = timer_entries(use_case, FakeUseCase("loop"))["tick"].values()

    # Act
    result = run()

    # Assert
    assert result == "tick"
    assert use_case.requests == [RewakeInboxesRequest()]


def test_should_advance_the_help_clocks_when_the_loop_entry_runs():
    # Arrange
    use_case = FakeUseCase("loop")
    [run] = timer_entries(FakeUseCase("tick"), use_case)["loop"].values()

    # Act
    result = run()

    # Assert
    assert result == "loop"
    assert use_case.requests == [AdvanceHelpClocksRequest()]
